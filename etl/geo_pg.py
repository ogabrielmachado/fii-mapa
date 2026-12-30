"""Lote manual na OCI. Simulação por padrão, sem chamadas ao D1."""
import argparse
import os
from pathlib import Path
import socket

import psycopg
from psycopg.rows import dict_row

from geo import catalogo, conferir, planejar
import main as m

FILA = """SELECT v.carga, p.chave_geo k, count(*) FILTER (WHERE
    NOT EXISTS (SELECT FROM public.pontos_manuais WHERE chave=p.chave_geo)
    AND (g.chave IS NULL OR (g.bloqueado=0 AND g.lat IS NULL
      AND g.precisao='Falha técnica' AND g.tentativas<3
      AND g.atualizado<now()-interval '1 day'))) n
    FROM public.versao_ativa v JOIN public.participacoes p ON p.carga=v.carga
    LEFT JOIN public.geocodificacoes g ON g.chave=p.chave_geo
    WHERE p.chave_geo IS NOT NULL GROUP BY v.carga,p.chave_geo ORDER BY n DESC,k"""

GRAVAR = """INSERT INTO public.geocodificacoes AS g(chave,lat,lon,fonte,precisao,tentativas)
    SELECT k,%s,%s,'Geoapify / OpenStreetMap',%s,1 FROM unnest(%s::text[]) AS t(k)
    WHERE NOT EXISTS (SELECT FROM public.pontos_manuais WHERE chave=k)
      AND EXISTS (SELECT FROM public.versao_ativa WHERE carga=%s)
    ON CONFLICT(chave) DO UPDATE SET lat=excluded.lat, lon=excluded.lon,
      precisao=excluded.precisao,tentativas=g.tentativas+1,atualizado=now()
    WHERE g.bloqueado=0 AND g.lat IS NULL AND g.precisao='Falha técnica'
      AND g.tentativas<3 AND g.atualizado<now()-interval '1 day'"""


def executar(db, cidades, limite, consultar=None):
    if not db.autocommit or not 1 <= limite <= 100:
        raise ValueError("Requer autocommit e limite de 1 a 100")
    # A conexão exclusiva mantém o bloqueio entre reservas já confirmadas.
    if not db.execute("SELECT pg_try_advisory_lock(217834) ok").fetchone()["ok"]:
        raise RuntimeError("Lote em andamento")
    try:
        linhas = db.execute(FILA).fetchall()
        fila, potencial = planejar(linhas, limite, cidades)
        print("Grupos", len(fila), "Participações potenciais", potencial)
        if not consultar or not fila:
            return 0, 0
        carga = linhas[0]["carga"]
        reservas = confirmados = 0
        for lote in fila[:limite]:
            if db.execute("SELECT carga FROM public.versao_ativa WHERE carga=%s", (carga,)).fetchone() is None:
                break
            if not db.execute("SELECT public.reservar_geo() ok").fetchone()["ok"]:
                break
            reservas += 1
            dados = next((d for _, d in lote if d.cep), lote[0][1])
            partes = dados.consulta
            try:
                lat, lon = consultar(", ".join(partes), lambda item: conferir(item, partes, dados.cep))
                estado = "Edificação" if lat is not None else "Sem confirmação"
            except m.CotaEsgotada:
                print("Franquia indisponível")
                break
            except RuntimeError:
                lat, lon, estado = None, None, "Falha técnica"
            with db.transaction():
                db.execute("SELECT pg_advisory_xact_lock(217832)")
                n = db.execute(GRAVAR, (lat, lon, estado, [k for k, _ in lote], carga)).rowcount
            if lat is not None:
                confirmados += n
            if estado == "Falha técnica":
                raise RuntimeError("Falha técnica na consulta")
        return reservas, confirmados
    finally:
        db.execute("SELECT pg_advisory_unlock(217834)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executar", action="store_true")
    parser.add_argument("--limite", type=int, default=100)
    args = parser.parse_args()
    if socket.gethostname() != "mapafiis-v2-hml-postgis":
        parser.error("Somente homologação")
    with Path(__file__).with_name("municipios.csv").open(encoding="utf-8-sig") as f:
        cidades = catalogo(f)
    if args.executar:
        chave = (Path(os.environ["CREDENTIALS_DIRECTORY"])/"geoapify").read_text().strip()
        if not chave:
            parser.error("Credencial ausente")
        os.environ["GEOAPIFY_API_KEY"] = chave
    with psycopg.connect(host="/var/run/postgresql", dbname="mapafiis", user="mapafiis_geo",
                         autocommit=True, row_factory=dict_row) as db:
        n, ok = executar(db, cidades, args.limite, m.geocode if args.executar else None)
        print("Reservas", n, "Chaves confirmadas", ok)
