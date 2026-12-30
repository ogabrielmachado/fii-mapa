"""Diagnóstico de produção via Run Command. Requer o SDK Python oci."""
import argparse
import base64
import datetime
import gzip
import hashlib
import os
from pathlib import Path
import time

import oci
from oci.compute_instance_agent import models


POSTGRES = Path(__file__).resolve().parents[1] / "postgres"


def preparar_ensaio(cota=False):
    nomes = ("schema.sql", "leitura.sql", "pontos_compactos.sql", "leitura.py", "ensaio_pontos.sh")
    if cota:
        nomes = ("cota_1500.sql", "ensaio_cota.sh")
    manifesto = "\n".join(f"{hashlib.sha256((POSTGRES / n).read_bytes()).hexdigest()}  {n}" for n in nomes)
    return f"""#!/bin/bash
set -eu
umask 077
[[ ( $(hostname -s) == mapafiis-v2-prod-postgis || $(hostname -s) == mapafiis-v2-hml-postgis ) && $(id -un) == ocarun ]]
cd "$(mktemp -d /var/tmp/consulta.XXXXXXXX)"
echo 'FII_fase=download'
for nome in {' '.join(nomes)}; do
    curl --max-time 12 -fsS "https://raw.githubusercontent.com/ogabrielmachado/fii-mapa/main/postgres/$nome" -o "$nome"
done
sha256sum -c <<'HASHES'
{manifesto}
HASHES
echo 'FII_fase=ensaio'
bash {nomes[-1]}
echo "FII_pacote=$PWD"
"""


def conectar():
    env = os.environ
    config = {
        "region": env["OCI_REGION"],
        "tenancy": env["OCI_TENANCY_OCID"],
        "user": env["OCI_USER_OCID"],
        "fingerprint": env["OCI_FINGERPRINT"],
        "key_content": env["OCI_PRIVATE_KEY"].replace("\\n", "\n"),
    }
    if config["region"] != "sa-saopaulo-1":
        raise ValueError("Região inesperada")
    compartimento = env["OCI_COMPARTMENT_OCID"]
    compute = oci.core.ComputeClient(config)
    nome = "mapafiis-v2-prod-postgis"
    instancias = compute.list_instances(compartimento, display_name=nome).data
    vm, = [i for i in instancias if i.lifecycle_state == "RUNNING" and i.display_name == nome]
    cliente = oci.compute_instance_agent.ComputeInstanceAgentClient(config)
    return cliente, compartimento, vm


def diagnosticar(ensaio=False, cota=False, dominio=False, backup=False, referencia=None):
    cliente, compartimento, vm = conectar()
    arquivo = POSTGRES / "conferir_rotinas.sh"
    texto = preparar_ensaio(cota) if ensaio or cota else arquivo.read_text(encoding="utf8")
    if backup:
        argumentos = ""
        if referencia:
            dia, total = referencia
            argumentos = f" {datetime.date.fromisoformat(dia).isoformat()} {int(total)}"
        fonte = (POSTGRES / "ensaio_externo.py").read_bytes()
        pacote = base64.b64encode(gzip.compress(fonte, mtime=0)).decode("ascii")
        texto = ("#!/bin/bash\nset -euo pipefail\n[[ $(id -un) == ocarun ]]\n"
                 f"echo '{pacote}' | base64 -d | gzip -dc | /opt/mapafiis/backup-env/bin/python -IB -{argumentos}\n")
    elif dominio:
        fonte = Path(__file__).with_name("conferir_dominio.py").read_text(encoding="utf8")
        pacote = base64.b64encode(gzip.compress(fonte.encode("utf8"))).decode("ascii")
        texto = ("#!/bin/bash\nset -euo pipefail\n[[ ( $(hostname -s) == mapafiis-v2-prod-postgis || $(hostname -s) == mapafiis-v2-hml-postgis ) ]]\n"
                 f"echo '{pacote}' | base64 -d | gzip -dc | python3 -IB - --lancamento\n")
    nome = "Ensaio cota PROD" if cota else "Ensaio pontos PROD" if ensaio else "Diagnostico PROD"
    return enviar(cliente, compartimento, vm, texto, nome)


def enviar(cliente, compartimento, vm, texto, nome, prazo=120):
    origem = models.InstanceAgentCommandSourceViaTextDetails(
        source_type="TEXT", text=texto)
    comando = models.CreateInstanceAgentCommandDetails(
        compartment_id=compartimento, display_name=nome,
        execution_time_out_in_seconds=prazo,
        target=models.InstanceAgentCommandTarget(instance_id=vm.id),
        content=models.InstanceAgentCommandContent(
            source=origem, output=models.InstanceAgentCommandOutputViaTextDetails(output_type="TEXT")))
    resposta = cliente.create_instance_agent_command(comando, retry_strategy=oci.retry.NoneRetryStrategy())
    if prazo > 120:
        print("FII_rodada=enviada", flush=True)
    for _ in range(60 + (prazo // 10 if prazo > 120 else 0)):
        time.sleep(10)
        for item in cliente.list_instance_agent_command_executions(compartimento, vm.id).data:
            if item.instance_agent_command_id != resposta.data.id or item.lifecycle_state in ("ACCEPTED", "IN_PROGRESS") or not item.content:
                continue
            for linha in (item.content.text or "").splitlines():
                if linha.startswith("FII_"):
                    print(linha)
            print(item.lifecycle_state, item.content.exit_code)
            return 0 if item.lifecycle_state == "SUCCEEDED" and item.content.exit_code == 0 else 1
    print("Sem resultado no prazo. Confira a execução na OCI.")
    return 2


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        modo = parser.add_mutually_exclusive_group()
        modo.add_argument("--ensaio-cota", action="store_true", help="Testar a cota sem consultar a Geoapify")
        modo.add_argument("--ensaio-pontos", action="store_true", help="Testar em cluster temporário na VM")
        modo.add_argument("--dominio", action="store_true", help="Verificar a V2 pública por HTTPS")
        modo.add_argument("--backup", action="store_true", help="Restaurar o backup diário em cluster temporário")
        parser.add_argument("--reservas", nargs=2, metavar=("DIA_UTC", "TOTAL"),
                            help="Exigir o total de reservas de uma data no backup")
        args = parser.parse_args()
        if args.reservas:
            if not args.backup:
                parser.error("--reservas exige --backup")
            dia, total = args.reservas
            try:
                if datetime.date.fromisoformat(dia) > datetime.datetime.now(datetime.UTC).date() or not 1 <= int(total) <= 1500:
                    raise ValueError
            except ValueError:
                parser.error("Informe data UTC até hoje e total entre 1 e 1500")
        raise SystemExit(diagnosticar(args.ensaio_pontos, args.ensaio_cota, args.dominio, args.backup, args.reservas))
    except Exception as erro:
        raise SystemExit(f"Falha no diagnóstico ({type(erro).__name__})") from None
