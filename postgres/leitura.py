"""Origem HTTP local do histórico, acessível pelo túnel privado da homologação."""
import json
from pathlib import Path
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

import psycopg
from psycopg.rows import dict_row

SQL = """
WITH fundo AS (
 SELECT f.carga, f.cnpj FROM public.versao_ativa v
 JOIN public.informes f ON f.carga=v.carga
 WHERE v.chave=1 AND (f.cnpj=%s OR f.ticker=%s)
 ORDER BY f.cnpj LIMIT 2
)
SELECT f.cnpj, h.data_referencia, h.revisao, h.total_imoveis, h.area_total, h.com_area
FROM fundo f LEFT JOIN public.historico_v2 h USING (carga,cnpj)
ORDER BY f.cnpj,h.data_referencia
"""


def indicadores(db, administrativo):
    campos = "publicado,resumo" + (",falhas,localizados,pendentes" if administrativo else "")
    linha = db.execute("SELECT " + campos + " FROM public.indicadores_carga").fetchone()
    if not linha:
        return 503, {"erro": "Sem carga ativa"}
    resumo = json.loads(linha.pop("resumo"))
    nomes = ("fundos", "com_ativos", "registros", "enderecos", "invalidos", "compartilhados",
             "repeticoes", "sem_area", "historico", "top3_pct", "periodos_sem_imoveis")
    return 200, {**linha, **{k: resumo[k] for k in nomes}}


def consultar(db, codigo):
    linhas = db.execute(SQL, (codigo, codigo.upper())).fetchall()
    if not linhas:
        return 404, {"erro": "Fundo não encontrado"}
    if linhas[0]["cnpj"] != linhas[-1]["cnpj"]:
        return 409, {"erro": "Consulte pelo CNPJ"}
    return 200, [{k: v for k, v in r.items() if k != "cnpj"}
                 for r in linhas if r["data_referencia"] is not None]


def fundo(db, codigo):
    candidatos = db.execute("""
        SELECT f.carga,f.cnpj,f.referencia,f.revisao,f.nome,f.isin,f.ticker,
               f.bolsa,f.segmento,f.administrador
        FROM public.versao_ativa v JOIN public.informes f ON f.carga=v.carga
        WHERE v.chave=1 AND (f.cnpj=%s OR f.ticker=%s) LIMIT 2
    """, (codigo, codigo.upper())).fetchall()
    if not candidatos:
        return 404, {"erro": "Fundo não encontrado"}
    if len(candidatos) > 1:
        return 409, {"erro": "Consulte pelo CNPJ"}
    ficha = candidatos[0]
    args = (ficha["carga"], ficha["cnpj"])
    ficha["carteira"] = db.execute("""
        SELECT p.id,p.nome AS descricao,p.endereco,p.area AS area_m2,p.tipo,
               g.lat,g.lon,p.cnpj AS cnpj_fundo
        FROM public.participacoes p LEFT JOIN public.pontos_ativos g ON g.chave=p.chave_geo
        WHERE p.carga=%s AND p.cnpj=%s ORDER BY p.nome COLLATE "C" NULLS FIRST,p.id
    """, args).fetchall()
    ficha["historico"] = db.execute("""
        SELECT data_referencia,revisao,total_imoveis,area_total,com_area
        FROM public.historico_v2 WHERE carga=%s AND cnpj=%s ORDER BY data_referencia
    """, args).fetchall()
    return 200, ficha


def carteira(db, codigo):
    linhas = db.execute("""
        SELECT f.referencia, f.revisao, p.id, p.nome AS descricao, p.endereco,
               p.area AS area_m2, p.tipo, f.cnpj AS cnpj_fundo
        FROM public.versao_ativa v
        JOIN public.informes f ON f.carga=v.carga
        LEFT JOIN public.participacoes p ON p.carga=f.carga AND p.cnpj=f.cnpj
        WHERE v.chave=1 AND f.cnpj=%s
        ORDER BY p.nome,p.id
    """, (codigo,)).fetchall()
    if not linhas:
        return 404, {"erro": "Fundo não encontrado"}
    return 200, {"referencia": linhas[0]["referencia"], "revisao": linhas[0]["revisao"],
                 "itens": [{k: v for k, v in r.items() if k not in ("referencia", "revisao")}
                           for r in linhas if r["id"] is not None]}


def catalogo(db, dados):
    rota = dados["rota"]
    if rota == "tipos":
        return 200, db.execute("""
            SELECT DISTINCT p.tipo COLLATE "C" AS tipo FROM public.versao_ativa v
            JOIN public.participacoes p ON p.carga=v.carga WHERE p.tipo<>'' ORDER BY 1
        """).fetchall()
    if rota == "fundos":
        q = dados["q"]
        return 200, db.execute("""
            SELECT f.cnpj,f.nome,f.ticker,f.segmento,f.bolsa,f.referencia
            FROM public.versao_ativa v JOIN public.informes f ON f.carga=v.carga
            WHERE strpos(upper(f.nome COLLATE "C"),upper(%s COLLATE "C"))>0
               OR strpos(f.cnpj,%s)>0 OR strpos(f.ticker,upper(%s COLLATE "C"))>0
            ORDER BY f.ticker IS NULL,f.ticker COLLATE "C",f.nome COLLATE "C" LIMIT 40
        """, (q,q,q)).fetchall()
    if rota not in ("imoveis", "detalhe"):
        raise ValueError("Rota inválida")
    return mapa(db, dados, geral=True)


def versao_mapa(db):
    db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
    linha = db.execute("SELECT carga FROM public.versao_ativa WHERE chave=1").fetchone()
    if not linha:
        raise ValueError("Sem carga ativa")
    return linha["carga"]


def pontos(db, dados):
    if dados.keys() - {"bbox", "tipo", "ticker", "q"}:
        return 400, {"erro": "Filtro desconhecido"}
    caixa = dados.get("bbox")
    if (not isinstance(caixa, list) or len(caixa) != 4 or
            any(type(v) not in (int, float) for v in caixa)):
        return 400, {"erro": "Recorte inválido"}
    oeste, sul, leste, norte = caixa
    if not (-180 <= oeste < leste <= 180 and -90 <= sul < norte <= 90):
        return 400, {"erro": "Recorte inválido"}
    filtros = [dados.get(k, "") for k in ("tipo", "ticker", "q")]
    if (any(not isinstance(v, str) or len(v) > 100 or "\x00" in v for v in filtros)
            or filtros[1] and not re.fullmatch("[a-zA-Z0-9]{4}11", filtros[1])):
        return 400, {"erro": "Filtro inválido"}
    filtros[2] = filtros[2].strip()
    valores = caixa + [v or None for v in filtros]
    # Psycopg 3.1 do Ubuntu usa marcadores nomeados. Apenas o SQL local é convertido.
    sql = Path(__file__).with_name("pontos_compactos.sql").read_text(encoding="utf8")
    sql = re.sub(r"\$(\d+)", r"%(p\1)s", sql)
    carga = versao_mapa(db)
    linhas = db.execute(sql, {f"p{i}": v for i, v in enumerate(valores, 1)}).fetchall()
    if len(linhas) > 900:
        return 422, {"erro": "Refine a busca ou reduza a área"}
    return 200, {"carga": carga, "pontos": linhas}


def mapa(db, dados, geral=False):
    if "carga" in dados and dados["carga"] != versao_mapa(db):
        return 409, {"erro": "Carga alterada. Atualize o mapa."}
    oeste, sul, leste, norte = dados["bbox"]
    if not (-180 <= oeste < leste <= 180 and -90 <= sul < norte <= 90):
        raise ValueError("Limites inválidos")
    pagina = dados["pagina"]
    if not isinstance(pagina, int) or not 1 <= pagina <= 999:
        raise ValueError("Limite excedido")
    sql = """
      SELECT p.id,p.nome,p.endereco,p.tipo,p.area,p.qualidade,f.cnpj,f.ticker,
             f.nome AS fundo,f.referencia,f.segmento,g.lat,g.lon,g.precisao
      FROM public.versao_ativa v JOIN public.informes f ON f.carga=v.carga
      JOIN public.participacoes p ON p.carga=f.carga AND p.cnpj=f.cnpj
      LEFT JOIN public.pontos_ativos g ON g.chave=p.chave_geo WHERE v.chave=1
    """
    args = []
    if not geral:
        sql += " AND ST_Intersects(g.geom, ST_MakeEnvelope(%s,%s,%s,%s,4326))"
        args.extend([oeste, sul, leste, norte])
    if geral:
        if dados["rota"] == "detalhe":
            return 200, db.execute(sql + " AND p.id=%s", args + [dados["id"]]).fetchall()
    if dados.get("tipo"):
        sql += " AND p.tipo=%s"
        args.append(dados["tipo"])
    if dados.get("ticker"):
        sql += " AND f.ticker=%s"
        args.append(dados["ticker"].upper())
    if dados.get("q"):
        sql += """ AND strpos(upper((p.nome||' '||p.endereco||' '||f.nome||' '||
                  f.cnpj||' '||coalesce(f.ticker,'')) COLLATE "C"),upper(%s COLLATE "C"))>0"""
        args.append(dados["q"].strip())
    sql += ' ORDER BY g.lat IS NULL,f.ticker IS NULL,f.ticker COLLATE "C",p.nome COLLATE "C" NULLS FIRST,p.id LIMIT 31 OFFSET %s'
    args.append((pagina-1)*30)
    return 200, db.execute(sql, args).fetchall()


def verificar_pedido(corpo, assinatura, publica="/opt/mapafiis/revisao_publica.pem"):
    import base64
    import subprocess
    import tempfile
    import time
    try:
        sig = base64.b64decode(assinatura, validate=True)
        if len(sig) != 64:
            return False
        with tempfile.NamedTemporaryFile() as msg, tempfile.NamedTemporaryFile() as arquivo:
            msg.write(corpo)
            msg.flush()
            arquivo.write(sig)
            arquivo.flush()
            res = subprocess.run(["/usr/bin/openssl", "pkeyutl", "-verify", "-rawin", "-pubin",
                                  "-inkey", publica, "-in", msg.name, "-sigfile", arquivo.name],
                                 capture_output=True, timeout=2)
        if res.returncode:
            return False
        ts = json.loads(corpo)["ts"]
        return type(ts) is int and abs(time.time()-ts) <= 60
    except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired):
        return False


FONTE = """ FROM public.versao_ativa v JOIN public.participacoes p ON p.carga=v.carga
 JOIN public.informes f ON f.carga=p.carga AND f.cnpj=p.cnpj
 LEFT JOIN public.pontos_ativos g ON g.chave=p.chave_geo """


def administrar(db, dados):
    rota = dados["rota"]
    if rota == "fila":
        filtros = {"Pendentes": "g.lat IS NULL", "Todos": "true",
                   "Manuais": "g.precisao='Verificação manual'",
                   "Sem confirmação": "g.precisao='Sem confirmação'",
                   "Falhas": "g.precisao='Falha técnica'"}
        pagina, q = dados["pagina"], dados["q"]
        if type(pagina) is not int or not 1 <= pagina <= 1000 or not isinstance(q, str) or len(q)>100:
            return 400, {}
        sql = """SELECT min(p.id) id,p.chave_geo chave,count(*) total,g.precisao,g.lat,g.lon""" + FONTE + """
          WHERE p.chave_geo IS NOT NULL AND """ + filtros[dados["filtro"]] + """
          GROUP BY p.chave_geo,g.precisao,g.lat,g.lon
          HAVING bool_or(strpos(upper(concat_ws(' ',p.chave_geo,p.nome,f.nome,f.ticker)),upper(%s))>0)
          ORDER BY total DESC,chave LIMIT 21 OFFSET %s"""
        return 200, db.execute(sql, (q, 20*(pagina-1))).fetchall()
    registro = dados["id"]
    if not re.fullmatch("[a-f0-9]{24}", registro):
        return 400, {}
    if rota == "detalhe":
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        linhas = db.execute("""SELECT p.carga,p.chave_geo chave,p.nome,p.endereco,
          coalesce(f.ticker,f.nome) fundo,g.precisao,g.lat,g.lon""" + FONTE + """
          WHERE p.chave_geo=(SELECT chave_geo FROM public.participacoes WHERE carga=v.carga AND id=%s)
          ORDER BY fundo,p.nome,p.id""", (registro,)).fetchall()
        if not linhas:
            return 404, {}
        log = db.execute("""SELECT id,to_char(criado AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI:SS') criado,
          motivo,lat,lon FROM public.revisoes_geo WHERE chave=%s ORDER BY id DESC LIMIT 20""",
                         (linhas[0]["chave"],)).fetchall()
        return 200, dict(results=linhas, log=log)
    if rota != "salvar":
        return 400, {}
    lat, lon = dados["lat"], dados["lon"]
    if not (lat is None and lon is None) and not (
        type(lat) in (int,float) and type(lon) in (int,float) and -34 <= lat <= 6 and -74 <= lon <= -28
    ):
        return 400, {}
    if type(dados["versao"]) is not int or not all(isinstance(dados[k],str) for k in ("carga","autor","motivo")):
        return 400, {}
    ok = db.execute("SELECT public.revisar_endereco(%s,%s,%s,%s,%s,%s,%s) ok",
                    (registro,dados["carga"],dados["versao"],dados["autor"],dados["motivo"],lat,lon)).fetchone()
    return (200 if ok["ok"] else 409), {"ok": ok["ok"]}


def horarios():
    import datetime
    import subprocess

    dados = {}
    for rotina in ("geo", "backup"):
        try:
            arquivo = Path("/var/lib/mapafiis-horarios", rotina)
            marca = arquivo.stat().st_mtime
            if marca > 0:
                with arquivo.open("rb") as estado:
                    valor = estado.read(8)
                dados[rotina] = int(marca)
                dados[rotina+"Estado"] = "ok" if valor in (b"", b"ok") else "erro"
        except OSError:
            pass
    for unidade, campo in (("mapafiis-backup.timer", "proximoBackup"), ("mapafiis-diario.timer", "proximoGeo")):
        try:
            saida = subprocess.check_output(
                ["/usr/bin/systemctl", "show", unidade,
                 "-p", "ActiveState", "-p", "NextElapseUSecRealtime"],
                env={"LC_ALL": "C", "TZ": "UTC"}, text=True, timeout=1,
                stderr=subprocess.DEVNULL)
            campos = dict(linha.split("=", 1) for linha in saida.splitlines() if "=" in linha)
            if campos.get("ActiveState") == "active":
                data = campos["NextElapseUSecRealtime"].split()
                instante = datetime.datetime.fromisoformat(data[1] + "T" + data[2])
                if data[-1] == "UTC":
                    dados[campo] = int(instante.replace(tzinfo=datetime.timezone.utc).timestamp())
        except (OSError, subprocess.SubprocessError, KeyError, IndexError, ValueError):
            pass
    return dados


class Origem(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path not in ("/mapa", "/pontos", "/catalogo", "/administracao"):
            self.send_error(404)
            return
        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
            if not 0 < tamanho <= 131072:
                raise ValueError()
            corpo = self.rfile.read(tamanho)
            if self.path == "/administracao" and not verificar_pedido(corpo, self.headers.get("X-Mapa-Assinatura", "")):
                self.send_error(403)
                return
            dados = json.loads(corpo)
            if not isinstance(dados, dict):
                raise ValueError()
        except ValueError:
            self.send_error(400)
            return
        if self.path == "/administracao":
            return self.responder(administrar, dados)
        if self.path == "/pontos":
            return self.responder(pontos, dados)
        self.responder(mapa if self.path == "/mapa" else catalogo, dados)


    def do_GET(self):
        if self.path == "/reservas":
            rotinas = horarios()
            return self.responder(lambda db, _: (200, dict(db.execute(
                "SELECT reservas FROM public.reservas_hoje").fetchone(), rotinas=rotinas)), None)
        if self.path in ("/saude", "/indicadores"):
            return self.responder(indicadores, self.path == "/indicadores")
        rota, _, valor = self.path[1:].partition("/")
        codigo = unquote(valor)
        if rota not in ("historico", "carteira", "fundo") or not re.fullmatch(
            r"[A-Za-z0-9]{4,12}|[0-9]{2}\.[0-9]{3}\.[0-9]{3}/[0-9]{4}-[0-9]{2}", codigo
        ):
            self.send_error(400)
            return
        self.responder({"carteira": carteira, "historico": consultar, "fundo": fundo}[rota], codigo)

    def responder(self, consulta, argumento):
        try:
            with psycopg.connect(host="/var/run/postgresql", dbname="mapafiis",
                                 user="mapafiis_api", connect_timeout=2,
                                 options="-c statement_timeout=2000 -c default_transaction_read_only=on",
                                 row_factory=dict_row) as db:
                if consulta is administrar and argumento.get("rota") == "salvar":
                    db.execute("SET TRANSACTION READ WRITE")
                status, dados = consulta(db, argumento)
            corpo = json.dumps(dados, allow_nan=False).encode()
        except (psycopg.Error, ValueError, KeyError, TypeError, AttributeError):
            self.send_error(503)
            return
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8789), Origem).serve_forever()
