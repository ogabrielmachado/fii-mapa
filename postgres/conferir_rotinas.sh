#!/bin/sh
# Diagnóstico local via OCI Run Command. Não inicia nem altera unidades.
set -eu
case "$(hostname -s)" in mapafiis-v2-prod-postgis|mapafiis-v2-hml-postgis) ;; *) exit 2 ;; esac
export LC_ALL=C TZ=UTC
falha=0
for nome in cvm backup; do
    unidade=mapafiis-$nome
    systemctl is-enabled --quiet "$unidade.timer" || falha=1
    systemctl is-active --quiet "$unidade.timer" || falha=1
    for campo in ActiveState NextElapseUSecRealtime LastTriggerUSec; do
        valor=$(systemctl show "$unidade.timer" -p "$campo" --value)
        printf 'FII_%s_%s=%s\n' "$nome" "$campo" "$(echo "$valor" | tr ' :' '_-')"
        if [ "$campo" = NextElapseUSecRealtime ] && [ -z "$valor" ]; then falha=1; fi
    done
    for campo in Result ExecMainStatus ExecMainExitTimestamp; do
        valor=$(systemctl show "$unidade.service" -p "$campo" --value)
        printf 'FII_%s_%s=%s\n' "$nome" "$campo" "$(echo "$valor" | tr ' :' '_-')"
        if [ "$campo" = Result ] && [ "$valor" != success ]; then falha=1; fi
    done
done
for unidade in multi-user.target mapafiis-geo.path mapafiis-api.service postgresql@16-main.service mapafiis-tunnel.service; do
    estado=$(systemctl show "$unidade" -p ActiveState --value)
    echo "FII_$unidade=$estado"
    if [ "$estado" != active ]; then
        falha=1
        for campo in SubState Result ExecMainStatus NRestarts; do
            valor=$(systemctl show "$unidade" -p "$campo" --value)
            echo "FII_${unidade}_$campo=$valor"
        done
    fi
done
echo "FII_geo_estado=$(systemctl show mapafiis-geo.service -p ActiveState --value)"
if curl -fsS --max-time 5 http://127.0.0.1:8789/saude >/dev/null; then
    api_ok=1
    echo FII_saude=ok
else
    echo "FII_saude_curl=$?"
    api_ok=0
    falha=1
fi
if publicacao=$(PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=10000' \
psql -XqAtw -h /var/run/postgresql -d mapafiis -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE mapafiis_etl;
SELECT 'FII_publicacao_utc=' || to_char(publicado AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24-MI-SS')
FROM cargas JOIN versao_ativa ON carga=id WHERE chave=1;
SELECT 'FII_cota_1500=' || CASE WHEN EXISTS (
    SELECT FROM pg_catalog.pg_proc f JOIN pg_catalog.pg_namespace n ON n.oid=f.pronamespace
    WHERE n.nspname='public' AND f.proname='reservar_geo' AND f.pronargs=0
    AND f.prosrc LIKE '%WHERE c.usados<1500%'
) AND EXISTS (
    SELECT FROM pg_catalog.pg_constraint c
    WHERE c.conrelid='public.geo_cota'::regclass AND c.conname='geo_cota_max_1500'
      AND pg_get_constraintdef(c.oid) LIKE '%usados <= 1500%'
) THEN 'ok' ELSE 'pendente' END;
SQL
) && [ -n "$publicacao" ]; then
    echo "$publicacao"
    echo "$publicacao" | grep -q '^FII_publicacao_utc=' || falha=1
    echo "$publicacao" | grep -q '^FII_cota_1500=ok$' || falha=1
else
    echo FII_publicacao_utc=indisponivel
    falha=1
fi
api_hash=$(sha256sum /opt/mapafiis/leitura.py)
echo "FII_api_sha256=${api_hash%% *}"
if [ "$api_ok" = 1 ] && { [ "${api_hash%% *}" = c593ef70834acdf47136fd07e33f6d57b06421ff72b3c608a2b4b30b027944b2 ] || [ "${api_hash%% *}" = e977895f83350d88bde0620504aad45fb942a6c81f13a076717ce0f3bb198ae6 ] || [ "${api_hash%% *}" = ac272cc16f0ff644dfa218137963f5be9d66937149f1084f588ec430e02e35cb ]; }; then
    pontos=$(curl --max-time 8 -fsS -d '{"bbox":[-74,-34,-28,6]}' http://127.0.0.1:8789/pontos)
    echo "$pontos" | python3 -c '
import json, sys
dados = json.load(sys.stdin)
locais = dados["pontos"]
assert len(dados["carga"]) == 64 and 0 < len(locais) <= 900
assert len({(p["lat"],p["lon"]) for p in locais}) == len(locais)
print("FII_pontos_ok",sum(p["registros"] for p in locais),len(locais))'
fi
hash=$(sha256sum /opt/mapafiis/geo/enderecos.py)
echo "FII_analisador=${hash%% *}"
[ "$api_ok" = 1 ] || exit 1
curl --max-time 10 -fsS http://127.0.0.1:8789/reservas | python3 -c '
import json, sys
print("FII_reservas=" + str(int(json.load(sys.stdin)["reservas"])))'
exit "$falha"
