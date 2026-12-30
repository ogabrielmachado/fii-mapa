"""Replica revisões de homologação em ordem, sem alterar a origem."""
import base64
import hashlib
import json
import os
import subprocess
import time
import urllib.request

import psycopg

PATH = "/api/interno/revisoes"
HOST = "https://mapafiis.com"


def buscar(ultimo, rota=PATH):
    caminho = f"{rota}?apos={ultimo}&ts={int(time.time())}"
    chave = os.path.join(os.environ["CREDENTIALS_DIRECTORY"], "assinatura.pem")
    # pkeyutl precisa de entrada com tamanho conhecido para Ed25519.
    import tempfile
    with tempfile.NamedTemporaryFile() as f:
        f.write(caminho.encode())
        f.flush()
        assinatura = subprocess.check_output([
            "openssl", "pkeyutl", "-sign", "-rawin", "-inkey", chave, "-in", f.name])
    req = urllib.request.Request(HOST + caminho, headers={
        "X-Mapa-Assinatura": base64.b64encode(assinatura).decode(),
        "User-Agent": "MapaFIIs-HML/1"})
    with urllib.request.urlopen(req, timeout=15) as res:
        if res.url != HOST + caminho:
            raise ValueError("Destino inesperado")
        return json.load(res)


def sincronizar(db, ler=buscar):
    with db.transaction(), db.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(217832)")
        cur.execute("SET LOCAL TIME ZONE 'UTC'")
        cur.execute("SELECT coalesce(max(id_d1),0) FROM public.origem_revisoes")
        ultimo = cur.fetchone()[0]
        eventos = ler(ultimo)
        if not isinstance(eventos, list) or len(eventos) > 25:
            raise ValueError("Lote inválido")
        for r in eventos:
            if type(r["id"]) is not int or r["id"] <= ultimo:
                raise ValueError("Sequência inválida")
            fontes = json.loads(r["fontes"])
            if not fontes or hashlib.sha256(("v1"+r["fontes"]).encode()).hexdigest() != r["carga"]:
                raise ValueError("Manifesto inconsistente")
            cur.execute("""
                SELECT c.id FROM public.cargas c
                WHERE c.publicado IS NOT NULL AND c.fontes::jsonb @> %s::jsonb
                 AND EXISTS (SELECT FROM public.participacoes p
                             WHERE p.carga=c.id AND p.chave_geo=%s)
                ORDER BY c.publicado DESC, c.id LIMIT 1
            """, (r["fontes"], r["chave"]))
            carga = cur.fetchone()
            if not carga:
                raise ValueError("Carga correspondente ainda indisponível")
            cur.execute("""INSERT INTO public.revisoes_geo
                (chave,carga,autor,motivo,criado,lat,lon)
                VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (r["chave"], carga[0], r["autor"], r["motivo"], r["criado"], r["lat"], r["lon"]))
            cur.execute("INSERT INTO public.origem_revisoes VALUES (%s,%s,%s)",
                        (r["id"], r["carga"], cur.fetchone()[0]))
            ultimo = r["id"]
        return len(eventos)


def sincronizar_geo(db, ler=buscar):
    # O ETL atualiza tentativas na mesma linha. Reiniciar a varredura após a última página.
    with db.transaction(), db.cursor() as cur:
        cur.execute("SET LOCAL TIME ZONE 'UTC'")
        cur.execute("SELECT ultimo FROM public.cursor_geo WHERE unico FOR UPDATE")
        ultimo = cur.fetchone()[0]
        lote = ler(ultimo, "/api/interno/geocodificacoes")
        if not isinstance(lote, list) or len(lote) > 100:
            raise ValueError("Página inválida")
        alteradas = 0
        for r in lote:
            if type(r["id"]) is not int or r["id"] <= ultimo:
                raise ValueError("Cursor inválido")
            ultimo = r["id"]
            cur.execute("""INSERT INTO public.geocodificacoes AS g
                (chave,lat,lon,fonte,precisao,tentativas,atualizado,bloqueado)
                VALUES (%(chave)s,%(lat)s,%(lon)s,%(fonte)s,%(precisao)s,
                        %(tentativas)s,%(atualizado)s,%(bloqueado)s)
                ON CONFLICT (chave) DO UPDATE SET lat=excluded.lat, lon=excluded.lon,
                    precisao=excluded.precisao, tentativas=excluded.tentativas,
                    atualizado=excluded.atualizado
                WHERE g.bloqueado=0 AND g.lat IS NULL AND g.fonte=excluded.fonte
                  AND excluded.tentativas>g.tentativas AND excluded.atualizado>=g.atualizado""", r)
            alteradas += cur.rowcount
        cur.execute("UPDATE public.cursor_geo SET ultimo=%s WHERE unico AND ultimo<>%s",
                    (ultimo if len(lote)==100 else 0,)*2)
        return alteradas


if __name__ == "__main__":
    with psycopg.connect(host="/var/run/postgresql", user="mapafiis_sync",
                         dbname="mapafiis", autocommit=True) as banco:
        print("Revisões replicadas", sincronizar(banco))
        print("Geocodificações replicadas", sincronizar_geo(banco))
