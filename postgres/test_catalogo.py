"""Ensaio exclusivo para cluster descartável com schema.sql, leitura.sql e mapa.sql."""
from leitura import catalogo, mapa, psycopg, dict_row
with psycopg.connect(dbname='mapafiis',row_factory=dict_row) as db:
    if not db.info.host.startswith("/var/tmp/"):
        raise RuntimeError("Use um cluster descartável")
    db.execute("""INSERT INTO cargas(id,fontes) VALUES('a','{}');
    INSERT INTO versao_ativa VALUES(1,'a');
    INSERT INTO informes(carga,cnpj,nome,ticker) VALUES('a','1','Fundo','ABCD11');
    INSERT INTO participacoes(carga,id,cnpj,chave_geo,tipo,nome,endereco) VALUES('a','i','1','end','Casa','Rua','Endereco'),('a','j','1',null,'Casa','Rua','Endereco');
    INSERT INTO geocodificacoes(chave,lat,lon,fonte) VALUES ('end',-21,-45,'teste');
    SET ROLE mapafiis_api""")
    d=dict(pagina=1,bbox=[-180,-90,180,90],q='rua')
    assert len(mapa(db,d)[1])==1
    assert len(catalogo(db,dict(d,rota='imoveis'))[1])==2
    assert catalogo(db,dict(d,rota='detalhe',id='j'))[1][0]['lat'] is None
    assert catalogo(db,dict(rota='fundos',q='abcd'))[1][0]['cnpj']=='1'
    assert catalogo(db,dict(rota='tipos'))[1]==[dict(tipo='Casa')]
    print('FII_catalogo_ok')
    db.rollback()
