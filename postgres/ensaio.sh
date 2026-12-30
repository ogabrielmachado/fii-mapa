#!/bin/bash
# Executar no servidor de homologação com permissão para criar bancos.
set -euo pipefail
umask 077
export PGHOST="${1:-/var/run/postgresql}"
[[ "$PGHOST" == /* && -d "$PGHOST" && "$PGHOST" != *,* ]] || exit 2
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGDATABASE
pasta=$(mktemp -d)
destino="ensaio_mapafiis_$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
criado=0
limpar() {
    if [[ "$criado" = 1 ]]; then
        dropdb "$destino"
    fi
    rm -f -- "$pasta/copia.dump"
    rmdir "$pasta"
}
trap limpar EXIT
resumo() {
    psql -XAt -v ON_ERROR_STOP=1 -d "$1" <<'SQL'
SELECT (SELECT count(*) FROM cargas),
       (SELECT count(*) FROM informes),
       (SELECT count(*) FROM participacoes),
       (SELECT count(*) FROM historico_v2),
       (SELECT carga FROM versao_ativa WHERE chave=1);
SELECT extversion FROM pg_extension WHERE extname='postgis';
SELECT 'SELECT count(*) FROM pontos_ativos; SELECT count(*) FROM revisoes_geo;'
WHERE EXISTS (SELECT FROM pg_extension WHERE extname='postgis')
\gexec
SQL
}
antes=$(resumo mapafiis)
pg_dump -Fc -d mapafiis -f "$pasta/copia.dump"
createdb -T template0 "$destino"
criado=1
pg_restore --exit-on-error --single-transaction -d "$destino" "$pasta/copia.dump"
depois=$(resumo "$destino")
[[ "$antes" == "$depois" ]] || { echo "Contagens, extensão ou versão ativa divergentes"; exit 1; }
if [[ "$depois" == *$'\n'* ]]; then
    psql -XAt -v ON_ERROR_STOP=1 -d "$destino" <<'SQL'
DO $$
BEGIN
 IF NOT ST_DWithin(ST_Point(-46,-23,4326)::geography, ST_Point(-46,-23,4326)::geography, 1)
 THEN RAISE EXCEPTION 'Falha no teste espacial'; END IF;
END;
$$;
SQL
fi
if [[ -n "${2:-}" ]]; then
    install -m 600 "$pasta/copia.dump" "$2"
fi
echo "Restauração isolada conferida"
