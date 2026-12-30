"""Somente em cluster de ensaio descartável."""
from leitura import indicadores, psycopg, dict_row, json

with psycopg.connect(dbname="mapafiis", row_factory=dict_row) as db:
    assert db.info.host.startswith("/var/tmp/")
    resumo = dict(fundos=1, com_ativos=1, registros=2, enderecos=2, invalidos=0,
                  compartilhados=0, repeticoes=0, sem_area=0, historico=1, top3_pct=100,
                  periodos_sem_imoveis=0)
    db.execute("SET ROLE mapafiis_api")
    assert indicadores(db, False)[0] == 503
    db.execute("RESET ROLE")
    db.execute("INSERT INTO cargas(id,fontes,resumo,publicado) VALUES('a','{}',%s,'2026-01-01 00:00:00-03')",
               (json.dumps(dict(resumo, interno=True)),))
    db.execute("""INSERT INTO cargas(id,fontes,erro) VALUES('b','{}','privado');
        INSERT INTO versao_ativa VALUES(1,'a');
        UPDATE cargas SET publicado='2026-01-01 00:00:00-03' WHERE id='a';
        INSERT INTO informes(carga,cnpj) VALUES('a','1');
        INSERT INTO participacoes(carga,id,cnpj,chave_geo) VALUES('a','i','1','end'),('a','j','1','outro');
        INSERT INTO geocodificacoes(chave,lat,lon,fonte) VALUES('end',-21,-45,'teste');
        SET ROLE mapafiis_api""")
    publico = dict(resumo, publicado="2026-01-01 03:00:00")
    assert indicadores(db, False) == (200, publico)
    assert indicadores(db, True) == (200, dict(publico, falhas=1, localizados=1, pendentes=1))
    print("FII_indicadores_ok")
