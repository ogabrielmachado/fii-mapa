"""Somente no cluster de ensaio descartável."""
import base64
import json
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from leitura import administrar, dict_row, psycopg, verificar_pedido

with tempfile.TemporaryDirectory() as d:
    chave, pub, msg = [d+"/"+k for k in ("chave","pub","msg")]
    subprocess.run(["openssl","genpkey","-algorithm","Ed25519","-out",chave],check=True)
    subprocess.run(["openssl","pkey","-in",chave,"-pubout","-out",pub],check=True)
    for atraso in (0,180):
        corpo = json.dumps({"ts":int(time.time())-atraso}).encode()
        with open(msg,"wb") as f:
            f.write(corpo)
        sig = base64.b64encode(subprocess.check_output(
            ["openssl","pkeyutl","-sign","-rawin","-inkey",chave,"-in",msg]))
        assert verificar_pedido(corpo,sig,pub) == (atraso == 0)
        assert not verificar_pedido(corpo+b" ",sig,pub)
        assert not verificar_pedido(corpo,sig,"revisao_publica.pem")

def abrir():
    db = psycopg.connect(dbname="mapafiis", row_factory=dict_row, autocommit=True)
    assert db.info.host.startswith("/var/tmp/")
    return db

a, b = "a"*24, "b"*24
with abrir() as db:
    db.execute("""INSERT INTO cargas(id,fontes) VALUES('ativa','{}');
        INSERT INTO versao_ativa VALUES(1,'ativa');
        INSERT INTO informes(carga,cnpj,nome,ticker) VALUES('ativa','1','Teste','ABCD11');
        INSERT INTO geocodificacoes(chave,lat,lon,fonte) VALUES('end',-21,-45,'teste')""")
    for i in (a,b):
        db.execute("INSERT INTO participacoes(carga,id,cnpj,chave_geo) VALUES('ativa',%s,'1','end')",(i,))

def chamar(dados, barreira=None):
    with abrir() as db:
        db.execute("SET ROLE mapafiis_api")
        db.execute("SET default_transaction_read_only=on")
        with db.transaction():
            if dados["rota"]=="salvar":
                db.execute("SET TRANSACTION READ WRITE")
            if barreira:
                barreira.wait(timeout=5)
            return administrar(db,dados)

fila = dict(rota="fila",pagina=1,q="abcd",filtro="Todos")
assert chamar(fila)[1][0]["total"] == 2
assert chamar(dict(fila,filtro="Pendentes")) == (200,[])
salvar = dict(rota="salvar",id=a,carga="ativa",versao=0,autor="teste",motivo="Conferido",lat=-22,lon=-44)
assert chamar(dict(salvar,carga="outra"))[0]==409
assert chamar(dict(salvar,lat=-60))[0]==400
assert chamar(dict(salvar,lat=None,lon=None))[0]==409
barreira = Barrier(2)
with ThreadPoolExecutor(2) as pool:
    respostas = list(pool.map(lambda i: chamar(dict(salvar,id=i),barreira)[0], (a,b)))
assert sorted(respostas)==[200,409]
assert chamar(dict(fila,filtro="Manuais"))[1][0]["lat"]==-22
detalhe = dict(rota="detalhe",id=b)
dados = chamar(detalhe)[1]
assert len(dados["results"])==2 and len(dados["log"])==1
assert chamar(dict(salvar,lat=None,lon=None,versao=dados["log"][0]["id"]))[0]==200
assert chamar(detalhe)[1]["results"][0]["lat"]==-21
with abrir() as db:
    assert not db.execute("SELECT has_table_privilege('mapafiis_api','revisoes_geo','INSERT') p").fetchone()["p"]
    assert db.execute("SELECT count(*) n FROM revisoes_geo WHERE autor='teste'").fetchone()["n"]==2
print("FII_admin_ok")
