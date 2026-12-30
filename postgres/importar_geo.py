"""Carga inicial das geocodificações da homologação via stdin JSON."""
import json
import sys

import psycopg

COLUNAS = ("chave", "lat", "lon", "fonte", "precisao", "tentativas", "atualizado", "bloqueado")


def importar(db, dados):
    if dados["revisoes"] or not dados["pontos"]:
        raise ValueError("Revisar origem e correspondência das cargas")
    linhas = [tuple(r[c] for c in COLUNAS) for r in dados["pontos"]]
    with db.transaction(), db.cursor() as cur:
        cur.execute("SET LOCAL TIME ZONE 'UTC'")
        cur.execute("SET LOCAL lock_timeout='5s'")
        cur.execute("SELECT current_database(), inet_client_addr()")
        if cur.fetchone() != ("mapafiis", None):
            raise ValueError("Destino incorreto")
        cur.execute("LOCK TABLE public.geocodificacoes, public.revisoes_geo IN SHARE ROW EXCLUSIVE MODE")
        cur.execute("SELECT count(*) FROM public.revisoes_geo")
        if cur.fetchone()[0]:
            raise ValueError("Existem revisões locais")
        cur.execute("CREATE TEMP TABLE origem ON COMMIT DROP AS SELECT " + ",".join(COLUNAS) +
                    " FROM public.geocodificacoes WITH NO DATA")
        with cur.copy("COPY origem FROM STDIN") as copia:
            for linha in linhas:
                copia.write_row(linha)
        cur.execute("INSERT INTO public.geocodificacoes (" + ",".join(COLUNAS) +
                    ") SELECT * FROM origem ON CONFLICT (chave) DO NOTHING")
        inseridas = cur.rowcount
        colunas = ",".join(COLUNAS)
        cur.execute(f"""WITH destino AS (SELECT {colunas} FROM public.geocodificacoes)
            (TABLE origem EXCEPT ALL TABLE destino) UNION ALL
            (TABLE destino EXCEPT ALL TABLE origem)""")
        if cur.fetchone():
            raise ValueError("Divergência na cópia, revertendo")
        cur.execute("SELECT count(geom) FROM public.pontos_ativos")
        localizados = cur.fetchone()[0]
        if localizados != sum(r[1] is not None for r in linhas):
            raise ValueError("Quantidade de pontos divergente")
        cur.execute("GRANT SELECT ON public.pontos_ativos TO mapafiis_api")
        return inseridas, localizados


if __name__ == "__main__":
    with psycopg.connect(host="/var/run/postgresql", dbname="mapafiis") as banco:
        print(importar(banco, json.load(sys.stdin)))
