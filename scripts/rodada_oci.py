"""Solicita uma rodada de geocodificação limitada ao saldo informado para hoje."""
import argparse
from datetime import datetime, timezone
import hashlib
import gzip
import base64
import subprocess
from diagnostico_oci import POSTGRES, conectar, enviar


def preparar(dia, base, saldo):
    if dia != datetime.now(timezone.utc).date().isoformat() or not (
        0 <= base <= 1400 and 100 <= saldo <= 999999
    ):
        raise ValueError("Verifique data UTC, reservas e saldo")
    commit = subprocess.check_output(["git","rev-parse","HEAD"], cwd=POSTGRES, text=True).strip()
    if len(commit) != 40 or not all(c in '0123456789abcdef' for c in commit):
        raise ValueError("Commit inválido")
    texto = """#!/bin/bash
set -euo pipefail
[[ ( $(hostname -s) == mapafiis-v2-prod-postgis || $(hostname -s) == mapafiis-v2-hml-postgis ) && $(id -un) == ocarun ]]
umask 077
cd "$(mktemp -d)"
echo "132fb5e6a57fcf5d0a274773e1d74f170b9a5729555f47203931a818d1320007  /opt/mapafiis/geo/geo_pg.py
36a0c71cb25d8697d6bbcf7000a9ac1de09cc188c9f82d6b7824ecd43535d536  /etc/systemd/system/mapafiis-geo.service" | sha256sum -c --quiet -
"""
    for arquivo in ("conferir_rotinas.sh","lote_geo.sh","rodada_geo.sh"):
        h = hashlib.sha256((POSTGRES/arquivo).read_bytes()).hexdigest()
        texto += f"""curl -fsS --max-time 30 https://raw.githubusercontent.com/ogabrielmachado/fii-mapa/{commit}/postgres/{arquivo} -o {arquivo}
echo '{h}  {arquivo}' | sha256sum -c --quiet -
"""
    return texto + f"bash rodada_geo.sh {dia} {base} {saldo}\n"


def executar(comando):
    destino = conectar()
    resultado = enviar(*destino, comando, "Rodada geo PROD", prazo=28800)
    if resultado:
        return resultado
    # A listagem da OCI pode devolver sucesso sem a saída da rodada.
    # Conferir separadamente, sem reenviar o comando que consome créditos.
    fonte = (POSTGRES/"conferir_rotinas.sh").read_bytes()
    pacote = base64.b64encode(gzip.compress(fonte, mtime=0)).decode()
    verificacao = """#!/bin/bash
set -euo pipefail
resultado=$(systemctl show mapafiis-geo.service -p Result --value)
echo "FII_geo_resultado=$resultado"
[[ $resultado == success ]]
inicio=$(systemctl show mapafiis-geo.service -p ExecMainStartTimestamp --value)
if [[ -n $inicio ]]; then
    journalctl -q --no-pager -o cat -u mapafiis-geo.service --since "$(date -d "$inicio" '+%F %T')" 2>/dev/null |
        grep -Ex 'Grupos [0-9]+ Participações potenciais [0-9]+|Reservas [0-9]+ Chaves confirmadas [0-9]+|Franquia indisponível' |
        tail -3 | sed 's/^/FII_geo_/' || echo FII_geo_sem_resumo
fi
echo 'PACOTE' | base64 -d | gzip -dc | sh | grep -E '^FII_(geo_estado|pontos_ok|reservas|cota_1500)'
""".replace("PACOTE", pacote)
    return enviar(*destino, verificacao, "Conferencia geo PROD")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dia-utc", required=True)
    parser.add_argument("--reservas", type=int, required=True)
    parser.add_argument("--saldo-confirmado", type=int, required=True)
    parser.add_argument("--executar", action="store_true")
    args = parser.parse_args()
    try:
        comando = preparar(args.dia_utc, args.reservas, args.saldo_confirmado)
        print("Máximo de lotes completos:", min(1500-args.reservas,args.saldo_confirmado)//100, flush=True)
        if args.executar:
            raise SystemExit(executar(comando))
    except Exception as erro:
        raise SystemExit(f"Falha ({type(erro).__name__}). Confira a OCI antes de repetir.") from None
