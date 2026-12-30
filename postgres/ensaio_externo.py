"""Restaura o objeto diário da OCI em cluster descartável, sem rede TCP."""
import base64
import datetime
import hashlib
import http.client
import json
from email.utils import parsedate_to_datetime
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

BUCKET = "mapafiis-v2-prod-pg-backups"


def baixar(cliente, data, arquivo):
    nome = f"diario-{data.toordinal() % 7}.dump"
    resposta = cliente.get_object(cliente.get_namespace().data, BUCKET, nome)
    modificado = parsedate_to_datetime(resposta.headers["last-modified"])
    if modificado.tzinfo is None or modificado.astimezone(datetime.UTC).date() != data:
        print("FII_backup_data_divergente")
        raise ValueError("Backup de outro dia UTC")
    print("FII_backup_utc=" + modificado.astimezone(datetime.UTC).isoformat())
    tamanho = int(resposta.headers["content-length"])
    if not 0 < tamanho <= 100_000_000:
        raise ValueError("Tamanho inválido")
    dados = resposta.data.raw.read(tamanho + 1)
    if len(dados) != tamanho or not dados.startswith(b"PGDMP"):
        raise ValueError("Dump incompleto ou inválido")
    if base64.b64encode(hashlib.md5(dados).digest()).decode() != resposta.headers["content-md5"]:
        raise ValueError("Checksum divergente")
    arquivo.write_bytes(dados)
    print("FII_bytes=" + str(tamanho), flush=True)


def consultar(rota, corpo=None):
    conexao = http.client.HTTPConnection("127.0.0.1", 8789, timeout=8)
    try:
        conexao.request("GET" if corpo is None else "POST", rota, corpo,
                        {"Content-Type": "application/json"})
        resposta = conexao.getresponse()
        if resposta.status != 200:
            raise ValueError("API indisponível")
        return json.load(resposta)
    finally:
        conexao.close()


def comparar(carga, contagens, restaurados=None):
    resumo = consultar("/saude")
    dados = consultar("/pontos", b'{"bbox":[-74,-34,-28,6]}')
    pontos = dados["pontos"]
    esperado = [resumo["fundos"], resumo["registros"], resumo["historico"],
                sum(p["registros"] for p in pontos), len(pontos)]
    print("FII_api=" + "_".join(map(str, esperado)))
    print("FII_mesma_carga=" + str(carga == dados["carga"]))
    difere = False
    if restaurados is not None:
        atuais = {(p["lat"], p["lon"]): p["registros"] for p in pontos}
        novos = atuais.keys() - restaurados.keys()
        removidos = restaurados.keys() - atuais.keys()
        alterados = sum(atuais[k] != restaurados[k] for k in atuais.keys() & restaurados.keys())
        print(f"FII_pontos_novos={len(novos)} removidos={len(removidos)} alterados={alterados}")
        difere = atuais != restaurados
    if difere or carga != dados["carga"] or contagens != esperado:
        print("FII_backup_divergente")
        raise ValueError("Versão ou contagens diferentes da API")


def conferir_reservas(sql, hoje, referencia=None):
    def total(dia):
        return int(sql("SELECT coalesce(sum(usados),0) FROM geo_cota "
                       f"WHERE dia=DATE '{dia.isoformat()}'"))

    restaurado = total(hoje)
    atual = consultar("/reservas")["reservas"]
    print(f"FII_reservas_backup={restaurado}")
    print(f"FII_reservas_api={atual}")
    if type(atual) is not int or not 0 <= atual <= 1500 or restaurado != atual:
        raise ValueError("Reservas do dia divergentes ou inválidas")
    if referencia:
        dia, esperado = referencia
        if dia > hoje or not 1 <= esperado <= 1500:
            raise ValueError("Referência de reservas inválida")
        encontrado = total(dia)
        print(f"FII_reservas_referencia={dia.isoformat()}_{encontrado}")
        if encontrado != esperado:
            raise ValueError("Reservas divergentes na data de referência")


def ensaiar(pasta, hoje, referencia):
    env = dict(PATH="/usr/lib/postgresql/16/bin:/usr/bin:/bin", PGHOST=str(pasta),
               PGUSER="postgres", PGDATABASE="postgres", LC_ALL="C.UTF-8")

    def rodar(*args):
        return subprocess.run(args, env=env, cwd=pasta, check=True, stdout=subprocess.PIPE,
                              text=True).stdout.strip()

    rodar("initdb", "-D", "dados", "-U", "postgres", "--auth-local=trust", "--auth-host=reject")
    rodar("pg_ctl", "-D", "dados", "-l", "log", "-o", f"-h '' -k {pasta}", "-w", "start")
    try:
        def sql(texto):
            return rodar("psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-c", texto)

        sql("CREATE ROLE mapafiis_api; CREATE ROLE mapafiis_geo; CREATE ROLE mapafiis_etl;"
            "CREATE ROLE mapafiis_sync; CREATE ROLE ocarun;")
        rodar("pg_restore", "--exit-on-error", "--single-transaction", "-d", "postgres", "externo.dump")
        contagens = sql("""
          SELECT (SELECT count(*) FROM informes WHERE carga=v.carga),
                 (SELECT count(*) FROM participacoes WHERE carga=v.carga),
                 (SELECT count(*) FROM historico_v2 WHERE carga=v.carga),
                 count(*), count(DISTINCT (lat,lon))
          FROM versao_ativa v JOIN cargas c ON c.id=v.carga
          JOIN participacoes p ON p.carga=v.carga JOIN pontos_ativos g ON g.chave=p.chave_geo
          WHERE v.chave=1 AND c.publicado IS NOT NULL AND g.geom IS NOT NULL
            AND ST_Intersects(g.geom, ST_MakeEnvelope(-74,-34,-28,6,4326))
          GROUP BY v.carga
        """)
        if not contagens or min(map(int, contagens.split("|"))) < 1:
            raise ValueError("Carga incompleta")
        print("FII_contagens=" + contagens.replace("|", "_"))
        carga = sql("SELECT carga FROM versao_ativa WHERE chave=1")
        # Exercita a troca e o gatilho apenas no banco restaurado.
        retorno = sql("""
          BEGIN;
          INSERT INTO cargas(id,fontes) VALUES ('ensaio-rollback','{}');
          UPDATE versao_ativa SET carga='ensaio-rollback' WHERE chave=1;
          SELECT count(*) FROM versao_ativa v JOIN cargas c ON c.id=v.carga
            WHERE v.carga='ensaio-rollback' AND c.publicado IS NOT NULL;
          ROLLBACK;
          SELECT carga FROM versao_ativa WHERE chave=1;
          SELECT count(*) FROM cargas WHERE id='ensaio-rollback';
        """)
        if retorno.splitlines() != ["1", carga, "0"]:
            raise ValueError("Falha ao reverter transação")
        print("FII_rollback_ok")
        linhas = sql("""
          SELECT g.lat,g.lon,count(*) FROM versao_ativa v
          JOIN participacoes p ON p.carga=v.carga JOIN pontos_ativos g ON g.chave=p.chave_geo
          WHERE v.chave=1 AND ST_Intersects(g.geom, ST_MakeEnvelope(-74,-34,-28,6,4326))
          GROUP BY g.lat,g.lon
        """)
        pontos = {}
        for linha in linhas.splitlines():
            lat, lon, total = linha.split("|")
            pontos[float(lat), float(lon)] = int(total)
        conferir_reservas(sql, hoje, referencia)
        comparar(carga, list(map(int, contagens.split("|"))), pontos)
        print("FII_backup_api_ok")
    finally:
        rodar("pg_ctl", "-D", "dados", "-m", "fast", "-w", "stop")


def executar():
    if socket.gethostname() not in ("mapafiis-v2-prod-postgis", "mapafiis-v2-hml-postgis") or not os.getuid():
        raise RuntimeError("Ambiente inesperado")
    import oci
    signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
    cliente = oci.object_storage.ObjectStorageClient({"region": "sa-saopaulo-1"}, signer=signer)
    with tempfile.TemporaryDirectory(dir="/tmp") as pasta:
        hoje = datetime.datetime.now(datetime.UTC).date()
        referencia = None
        if len(sys.argv) > 1:
            dia, total = sys.argv[1:]
            referencia = datetime.date.fromisoformat(dia), int(total)
        baixar(cliente, hoje, Path(pasta) / "externo.dump")
        ensaiar(Path(pasta), hoje, referencia)
        if datetime.datetime.now(datetime.UTC).date() != hoje:
            raise ValueError("Dia UTC mudou durante o ensaio")
    print("FII_ensaio_ok")


if __name__ == "__main__":
    executar()
