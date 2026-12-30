#!/bin/bash
# Uma janela de saldo, sem reaproveitamento na virada UTC. Executar como ocarun.
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C TZ=UTC
[[ $# == 3 && $1 == "$(date -u +%F)" && $2 =~ ^(0|[1-9][0-9]{0,3})$ && $3 =~ ^[1-9][0-9]{0,5}$ ]] || exit 2
export DIA_GEO=$1 BASE_GEO=$2
saldo=$3
((BASE_GEO <= 1500)) || exit 2
# Trava separada da trava de disparo. Sem arquivos de estado ou credenciais.
exec 8</var/lib/mapafiis-geo
flock -n 8 || { echo FII_rodada=ocupada; exit 1; }
estado() { systemctl show mapafiis-geo.service -p "$1" --value; }
while (( saldo >= 100 && 1500 - BASE_GEO >= 100 )); do
    [[ $(date -u +%F) == "$DIA_GEO" && $(date -u +%H%M) < 2325 ]] || break
    if ! saida=$(bash lote_geo.sh --saldo-confirmado "$saldo"); then
        echo FII_rodada=interrompida
        grep '^FII_lote=' <<<"$saida" || true
        exit 1
    fi
    grep -qx FII_lote=iniciado <<<"$saida"
    inicio=$(estado ExecMainStartTimestampMonotonic)
    [[ $inicio =~ ^[1-9][0-9]*$ ]]
    prazo=$((SECONDS+1860))
    while [[ $(estado ActiveState) == activating ]]; do
        ((SECONDS < prazo)) || exit 1
        sleep 10
    done
    [[ $(estado ActiveState) == inactive && $(estado Result) == success &&
       $(estado ExecMainStatus) == 0 && $(estado ExecMainStartTimestampMonotonic) == "$inicio" ]]
    [[ $(date -u +%F) == "$DIA_GEO" ]]
    resumo=$(sh conferir_rotinas.sh)
    atual=$(sed -n 's/^FII_reservas=//p' <<<"$resumo")
    [[ $atual =~ ^(0|[1-9][0-9]{0,3})$ ]]
    echo "FII_reservas=$atual"
    grep '^FII_pontos_ok ' <<<"$resumo"
    (( atual >= BASE_GEO && atual <= BASE_GEO+100 )) || exit 1
    # Lote parcial pode significar fila esgotada, mudança de carga ou 429.
    if (( atual != BASE_GEO+100 )); then echo FII_rodada=lote_parcial; exit 0; fi
    BASE_GEO=$atual
    saldo=$((saldo-100))
done
echo FII_rodada=fim_da_janela
