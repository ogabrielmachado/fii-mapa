"""Executar somente em cluster de ensaio descartável."""
from revisoes import sincronizar_geo
from revisoes import sincronizar, hashlib, psycopg

with psycopg.connect(dbname="mapafiis", autocommit=True) as db:
    assert db.info.host.startswith("/var/tmp/")
    db.execute("""INSERT INTO cargas(id,fontes) VALUES('a','{"2024":"abc","2025":"def"}');
      INSERT INTO versao_ativa VALUES(1,'a');
      INSERT INTO informes(carga,cnpj) VALUES('a','1');
      INSERT INTO participacoes(carga,id,cnpj,chave_geo) VALUES('a','i','1','end');
      INSERT INTO geocodificacoes(chave,lat,lon,fonte) VALUES('end',-21,-45,'teste')""")
    fontes = '{"2025":"def"}'
    evento = dict(id=1, chave='end', carga=hashlib.sha256(('v1'+fontes).encode()).hexdigest(),
                  autor='teste', motivo='revisão teste', criado='2026-12-25 00:00:00',
                  lat=-20, lon=-46, fontes=fontes)

    def aplicar(*itens):
        db.execute("SET ROLE mapafiis_sync")
        try:
            return sincronizar(db, lambda ultimo: [i for i in itens if i['id'] > ultimo])
        finally:
            db.execute("RESET ROLE")

    try:
        aplicar(evento, dict(evento,id=2,chave='ausente'))
    except ValueError:
        pass
    else:
        raise AssertionError()
    assert db.execute("select count(*) from revisoes_geo").fetchone()[0] == 0
    assert aplicar(evento) == 1 and aplicar(evento) == 0
    assert db.execute("select lat from pontos_ativos").fetchone()[0] == -20
    assert aplicar(dict(evento,id=3,lat=None,lon=None)) == 1
    assert db.execute("select lat from pontos_ativos").fetchone()[0] == -21
    def geo(lote):
        db.execute("SET ROLE mapafiis_sync")
        try:
            return sincronizar_geo(db, lambda cursor, rota: lote)
        finally:
            db.execute("RESET ROLE")

    ponto = dict(id=1,chave='novo',lat=None,lon=None,fonte='teste',precisao=None,
                 atualizado='2026-12-01 00:00:00',tentativas=1,bloqueado=0)
    assert geo([ponto]) == 1
    ok = dict(ponto,lat=-23,lon=-45,tentativas=2)
    assert geo([ok]) == 1 and geo([ok]) == 0
    db.execute("INSERT INTO participacoes(carga,id,cnpj,chave_geo) VALUES ('a','j','1','novo')")
    assert aplicar(dict(evento,id=4,chave='novo')) == 1
    assert geo([dict(ok,lat=-22,tentativas=3)]) == 0
    assert db.execute("select lat from pontos_ativos where chave='novo'").fetchone()[0] == -20
    assert aplicar(dict(evento,id=5,chave='novo',lat=None,lon=None)) == 1
    assert db.execute("select lat from pontos_ativos where chave='novo'").fetchone()[0] == -23
    assert geo([dict(ponto,id=i,chave=str(i)) for i in range(1,101)]) == 100
    assert db.execute("select ultimo from cursor_geo").fetchone()[0] == 100
    assert geo([]) == 0
    assert db.execute("select ultimo from cursor_geo").fetchone()[0] == 0
    print("FII_revisoes_ok")
