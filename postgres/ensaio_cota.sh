#!/bin/bash
# Cluster isolado em socket privado. Nenhuma credencial ou chamada ao provedor.
set -euo pipefail
umask 077
[[ $EUID != 0 ]]
cd "$(dirname "$0")"
export PATH=/usr/lib/postgresql/16/bin:/usr/bin:/bin
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGDATABASE
export PGUSER=postgres PGPORT=55438
PGHOST=$(mktemp -d /var/tmp/cota.XXXXXXXX)
export PGHOST
[[ $PGHOST == /var/tmp/cota.???????? ]]
initdb -U postgres -D "$PGHOST/db" -A trust --locale=C.UTF-8 >/dev/null
pg_ctl -D "$PGHOST/db" -o "-c listen_addresses='' -k $PGHOST -p $PGPORT" -l "$PGHOST/log" -w start
limpar() {
    pg_ctl -D "$PGHOST/db" -m fast -w stop &&
        python3 -I -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$PGHOST"
}
trap limpar EXIT
createdb mapafiis
psql -Xq -v ON_ERROR_STOP=1 -d mapafiis <<'SQL'
CREATE ROLE mapafiis_geo;
CREATE TABLE geo_cota(dia date PRIMARY KEY, usados integer NOT NULL CHECK(usados BETWEEN 0 AND 3000));
CREATE VIEW reservas_hoje AS SELECT coalesce((SELECT usados FROM geo_cota
 WHERE dia=(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date),0) reservas;
CREATE FUNCTION reservar_geo() RETURNS boolean LANGUAGE sql AS 'SELECT false';
REVOKE ALL ON FUNCTION reservar_geo() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION reservar_geo() TO mapafiis_geo;
INSERT INTO geo_cota VALUES ((now() AT TIME ZONE 'UTC')::date-1,2100);
\i cota_1500.sql
\i cota_1500.sql
SQL
python3 -IB - <<'PY'
import psycopg
from concurrent.futures import ThreadPoolExecutor
def abrir():
    db=psycopg.connect(dbname='mapafiis',autocommit=True)
    assert db.info.host.startswith('/var/tmp/cota.') and db.info.server_version//10000==16
    return db
def reservar(i):
    with abrir() as db:
        db.execute("SET ROLE mapafiis_geo")
        db.execute("SET TIME ZONE 'America/Sao_Paulo'")
        return db.execute("SELECT reservar_geo()").fetchone()[0]
with abrir() as db:
    assert reservar(0)
    assert db.execute("SELECT reservas FROM reservas_hoje").fetchone()==(1,)
    db.execute("UPDATE geo_cota SET usados=1499 WHERE usados=1")
    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(reservar,range(8)))==1
    assert not reservar(0)
    assert db.execute("SELECT reservas FROM reservas_hoje").fetchone()==(1500,)
    assert db.execute("SELECT max(usados) FROM geo_cota").fetchone()==(2100,)
    try:
        db.execute("UPDATE geo_cota SET usados=1501 WHERE usados=1500")
    except psycopg.errors.CheckViolation:
        pass
    else:
        raise AssertionError()
    assert not db.execute("SELECT has_table_privilege('mapafiis_geo','geo_cota','UPDATE')").fetchone()[0]
    print('FII_cota_pg16_ok=1500')
PY
