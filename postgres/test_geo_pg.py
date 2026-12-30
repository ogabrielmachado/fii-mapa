"""Somente em cluster descartável."""
from concurrent.futures import ThreadPoolExecutor
from geo_pg import executar, psycopg, dict_row, catalogo, m


def abrir():
    db = psycopg.connect(dbname="mapafiis", autocommit=True, row_factory=dict_row)
    assert db.info.host.startswith("/var/tmp/")
    return db


with open("municipios.csv", encoding="utf-8-sig") as f:
    cidades = catalogo(f)

with abrir() as db, abrir() as admin:
    admin.execute("""INSERT INTO cargas(id,fontes) VALUES('v','{}');
      INSERT INTO versao_ativa VALUES(1,'v');
      INSERT INTO informes(carga,cnpj) VALUES('v','1');
      INSERT INTO participacoes(carga,id,cnpj,chave_geo) VALUES
      ('v','a','1','Av. Paulista, 100, São Paulo/SP'),
      ('v','b','1','Avenida Paulista, 100, Sao Paulo/SP'),
      ('v','c','1','Rua A, 10, São Paulo/SP'),
      ('v','d','1','Rua B, 20, São Paulo/SP'),
      ('v','e','1','Rua C, 30, São Paulo/SP');
      INSERT INTO geocodificacoes(chave,fonte,bloqueado) VALUES('Rua C, 30, São Paulo/SP','teste',1);
      INSERT INTO revisoes_geo(chave,carga,autor,motivo,lat,lon)
        VALUES('Rua B, 20, São Paulo/SP','v','teste','teste',-22,-46)""")
    db.execute("SET ROLE mapafiis_geo")
    assert executar(db,cidades,25)==(0,0)
    assert not admin.execute("SELECT * FROM geo_cota").fetchall()
    def provedor(endereco, validar):
        assert validar(dict(street="Avenida Paulista",city="São Paulo",housenumber=100,state_code="SP"))
        assert admin.execute("SELECT reservas FROM reservas_hoje").fetchone()["reservas"]==1
        return -23,-46
    assert executar(db,cidades,1,provedor)==(1,2)
    def falha(*args):
        raise RuntimeError()
    try:
        executar(db,cidades,25,falha)
    except RuntimeError as e:
        assert "Falha técnica" in str(e)
    else:
        raise AssertionError()
    assert executar(db,cidades,25,provedor)==(0,0)
    admin.execute("UPDATE geocodificacoes SET atualizado=now()-interval '2 days' WHERE precisao='Falha técnica'")
    def manual(*args):
        admin.execute("""INSERT INTO revisoes_geo(chave,carga,autor,motivo,lat,lon)
             VALUES('Rua A, 10, São Paulo/SP','v','teste','teste',-21,-46)""")
        return -23,-46
    assert executar(db,cidades,25,manual)==(1,0)
    assert admin.execute("SELECT count(*) n FROM pontos_ativos WHERE lat IS NOT NULL").fetchone()["n"]==4
    admin.execute("UPDATE geo_cota SET usados=1499")
    def reservar(_):
        with abrir() as c:
            c.execute("SET ROLE mapafiis_geo")
            return c.execute("SELECT reservar_geo() ok").fetchone()["ok"]
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(reservar,range(2)))==1
    assert db.execute("SELECT reservas FROM reservas_hoje").fetchone()["reservas"]==1500
    assert not db.execute("SELECT has_table_privilege('mapafiis_geo','geo_cota','UPDATE') p").fetchone()["p"]
print("FII_geo_ok")
