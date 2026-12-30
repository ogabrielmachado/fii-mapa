"""Calcula hashes reproduzíveis da carga em PostgreSQL 16 pelo socket local."""
import hashlib
import json
import os

import psycopg

ORDEM = {
    "cargas": "1",
    "informes": "1,2,3",
    "participacoes": "1,2,3",
    "historico_v2": "1,2,3",
    "versao_ativa": "1",
}


def verificar(db):
    hashes = {}
    db.execute("SET LOCAL TIME ZONE 'UTC'")
    db.execute("SET LOCAL DateStyle = 'ISO, YMD'")
    db.execute("SET LOCAL extra_float_digits = 1")
    db.execute("SET LOCAL client_encoding = 'UTF8'")
    for tabela, ordem in ORDEM.items():
        digest = hashlib.sha256()
        with db.cursor().copy(
            f"COPY (SELECT * FROM public.{tabela} ORDER BY {ordem}) TO STDOUT"
        ) as copia:
            for linha in copia:
                digest.update(linha)
        hashes[tabela] = digest.hexdigest()
    return hashes


if __name__ == "__main__":
    socket = os.environ.get("PGHOST", "/var/run/postgresql")
    if not socket.startswith("/") or "," in socket or os.getenv("PGHOSTADDR"):
        raise SystemExit("Use um único socket local")
    with psycopg.connect(host=socket, dbname="mapafiis") as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        if db.info.user == "ocarun":
            db.execute("SET LOCAL ROLE mapafiis_etl")
        print(json.dumps(verificar(db), indent=2))
