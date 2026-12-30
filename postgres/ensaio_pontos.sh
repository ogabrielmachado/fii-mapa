#!/bin/bash
# PostgreSQL 16 temporário, somente socket privado, sem conexão ao serviço ativo.
set -euo pipefail
umask 077
[[ $EUID != 0 ]]
cd "$(dirname "$0")"
export PATH="/usr/lib/postgresql/16/bin:/usr/bin:/bin"
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGDATABASE PGUSER
PGHOST=$(mktemp -d /var/tmp/pontos.XXXXXXXX)
export PGHOST
export PGPORT=55439
[[ $PGHOST == /var/tmp/pontos.???????? ]]
initdb -D "$PGHOST/db" -A trust --locale=C.UTF-8 >/dev/null
pg_ctl -D "$PGHOST/db" -o "-c listen_addresses='' -k $PGHOST -p $PGPORT" -l "$PGHOST/log" -w start
limpar() {
    pg_ctl -D "$PGHOST/db" -m fast -w stop &&
        python3 -I -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$PGHOST"
}
trap limpar EXIT
createdb mapafiis
for sql in schema leitura; do
    psql -Xq -v ON_ERROR_STOP=1 -d mapafiis -f "$sql.sql" >/dev/null
done
python3 -EsB - <<'PY'
from leitura import psycopg, dict_row, pontos, mapa
from time import monotonic
with psycopg.connect(dbname="mapafiis",row_factory=dict_row) as db:
    assert db.info.host.startswith("/var/tmp/pontos.") and db.info.server_version//10000 == 16
    db.execute("""
        INSERT INTO cargas(id,fontes) VALUES('a','{}');
        INSERT INTO versao_ativa VALUES(1,'a');
        INSERT INTO informes(carga,cnpj,nome,ticker) VALUES('a','1','Fundo','ABCD11');
        INSERT INTO geocodificacoes(chave,lat,lon,fonte)
            SELECT i::text,-21,-45+i/10000.0,'teste' FROM generate_series(1,1000) i;
        INSERT INTO participacoes(carga,id,cnpj,chave_geo,tipo,nome,endereco)
            SELECT 'a',i::text,'1',((i-1)%1000+1)::text,'Casa','Rua','A'
            FROM generate_series(1,6000) i;
        INSERT INTO revisoes_geo(chave,carga,autor,motivo,lat,lon)
            VALUES('1','a','teste','ensaio',-21,-45);
        ANALYZE;
        SET ROLE mapafiis_api""")
    db.commit()
    db.execute("SET default_transaction_read_only=on")
    db.commit()
    dados=dict(bbox=[-45,-21,-44.95,-20],q="rua",tipo="Casa",ticker="abcd11")
    inicio=monotonic()
    status,r=pontos(db,dados)
    ms=(monotonic()-inicio)*1000
    assert status==200 and r["carga"]=="a" and len(r["pontos"])==500
    assert r["pontos"][0]["lon"]==-45 and all(p["registros"]==6 for p in r["pontos"])
    db.commit()
    assert pontos(db,dict(dados,bbox=[-74,-34,-28,6]))[0]==422
    db.commit()
    assert mapa(db,dict(dados,pagina=1,carga="b"))[0]==409
    db.commit()
    assert len(mapa(db,dict(dados,pagina=1,carga="a"))[1])==31
    print(f"FII_ensaio_pg16=500_locais_3000_registros_{ms:.1f}ms")
PY
