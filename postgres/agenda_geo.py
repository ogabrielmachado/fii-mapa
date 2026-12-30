"""Usar no diretório do geocodificador da VM. Sem chamadas ao importar."""
from datetime import datetime, timezone
from pathlib import Path
import os
import socket
import sys
from zoneinfo import ZoneInfo


def processar(db, cidades, geo, diario, relogio=lambda: datetime.now(timezone.utc)):
    inicio = relogio()
    brasilia = ZoneInfo("America/Sao_Paulo")

    def janela():
        agora = relogio()
        if agora.date() != inicio.date() or agora.astimezone(brasilia).date() != inicio.date():
            raise RuntimeError("Aguardar alinhamento dos dias UTC e Brasília")

    esgotada = False

    def consultar(*args):
        janela()
        nonlocal esgotada
        try:
            return geo.m.geocode(*args)
        except geo.m.CotaEsgotada:
            esgotada = True
            raise

    # A função SQL já reserva atomicamente antes de cada pedido. O bloqueio
    # externo mantém a mesma conexão exclusiva durante toda a sequência.
    if not db.execute("SELECT pg_try_advisory_lock(217834) ok").fetchone()["ok"]:
        raise RuntimeError("Já existe um lote em andamento")
    try:
        total = 0
        for _ in range(15 if diario else 1):
            janela()
            n, ok = geo.executar(db, cidades, 100, consultar)
            print("Reservas", n, "Chaves confirmadas", ok, flush=True)
            total += n
            if esgotada:
                raise RuntimeError("Franquia indisponível")
            if n < 100:
                break
        return total
    finally:
        db.execute("SELECT pg_advisory_unlock(217834)")


def executar():
    if socket.gethostname() != "mapafiis-v2-prod-postgis" or sys.argv[1:] not in (["diario"], ["manual"]):
        raise SystemExit(2)
    import geo_pg as geo
    chave = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "geoapify").read_text().strip()
    if not chave:
        raise RuntimeError("Credencial ausente")
    os.environ["GEOAPIFY_API_KEY"] = chave
    with Path(__file__).with_name("municipios.csv").open(encoding="utf-8-sig") as f:
        cidades = geo.catalogo(f)
    with geo.psycopg.connect(host="/var/run/postgresql", dbname="mapafiis", user="mapafiis_geo",
                              autocommit=True, row_factory=geo.dict_row) as db:
        processar(db, cidades, geo, sys.argv[1] == "diario")


if __name__ == "__main__":
    executar()
