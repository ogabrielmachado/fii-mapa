#!/bin/bash
# No diretório postgres, como ocarun. Sem argumentos, somente diagnóstico.
set -euo pipefail
cd "$(dirname "$0")"
[[ $(hostname -s) == mapafiis-v2-prod-postgis && $(id -un) == ocarun ]]
alvo=/var/lib/mapafiis-geo/executar
[[ -f $alvo && ! -L $alvo ]]
exec 9<"$alvo"
flock -n 9 || { echo FII_lote=ocupado; exit 1; }
relatorio=$(sh conferir_rotinas.sh) || { echo "$relatorio"; exit 1; }
echo "$relatorio"
grep -qx 'FII_cota_1500=ok' <<<"$relatorio"
grep -qx 'FII_geo_estado=inactive' <<<"$relatorio"
reservas=$(sed -n 's/^FII_reservas=//p' <<<"$relatorio")
[[ $reservas =~ ^(0|[1-9][0-9]{0,3})$ ]]
restam=$((1500-reservas))
((restam >= 0)) || restam=0
maximo=$((restam < 100 ? restam : 100))
echo "FII_limite_lote=$maximo"
if [[ $# == 0 ]]; then exit 0; fi
[[ $# == 2 && $1 == --saldo-confirmado && $2 =~ ^[1-9][0-9]{0,5}$ ]] || exit 2
# Exigir margem para o lote completo, inclusive na virada do dia UTC.
((maximo > 0 && $2 >= 100)) || { echo FII_lote=saldo_insuficiente; exit 1; }
[[ $(systemctl show mapafiis-geo.service -p ActiveState --value) == inactive ]]
# O timer executa no quinto minuto após o boot e diariamente por calendário.
export LC_ALL=C TZ=UTC
read -r uptime _ </proc/uptime
proximo=$(systemctl show mapafiis-backup.timer -p NextElapseUSecRealtime --value)
if [[ -z $proximo ]] || ! instante=$(date -d "$proximo" +%s) ||
   (( ${uptime%%.*} < 360 || instante - $(date +%s) <= 1800 )) ||
   [[ $(systemctl show mapafiis-backup.service -p ActiveState --value) != inactive ]]; then
    echo FII_lote=aguardar_backup
    exit 1
fi
antes=$(systemctl show mapafiis-geo.service -p ExecMainStartTimestampMonotonic --value)
[[ $antes =~ ^[0-9]+$ ]]
# A rodada automática é vinculada à data e à leitura feita antes deste lote.
if [[ -n ${DIA_GEO:-} ]]; then
    [[ $(date -u +%F) == "$DIA_GEO" && $(date -u +%H%M) < 2325 ]]
    [[ $reservas == "${BASE_GEO:?}" ]]
    [[ $(systemctl show mapafiis-cvm.service -p ActiveState --value) == inactive ]]
fi
touch -c "$alvo"
echo FII_lote=solicitado
# Não liberar a trava até observar a nova execução ou sinalizar resultado incerto.
for tentativa in {1..30}; do
    sleep 1
    agora=$(systemctl show mapafiis-geo.service -p ExecMainStartTimestampMonotonic --value)
    if [[ $agora =~ ^[0-9]+$ && $agora != "$antes" ]]; then
        echo FII_lote=iniciado
        exit 0
    fi
done
echo FII_lote=incerto_nao_repetir
exit 1
