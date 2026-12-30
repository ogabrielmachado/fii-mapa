#!/bin/bash
# Executar como administrador na PROD somente para a transição 8127772 → 34161e5.
set -euo pipefail
[[ $EUID == 0 && $(hostname -s) == mapafiis-v2-prod-postgis ]]
umask 077
origem=$(dirname "$(realpath "$0")")/../etl/enderecos.py
exec 8</var/lib/mapafiis-geo
flock -n 8 || { echo FII_rodada=ocupada; exit 1; }
exec 9</var/lib/mapafiis-geo/executar
flock -n 9 || { echo FII_lote=ocupado; exit 1; }
cd /opt/mapafiis/geo
anterior=fb0ed2c19d189a3b910b7b3e8b80846a173a0fbbb567db43b12f46fed0931ac3
novo=9100fd28ef78250b12410f2ab2ed5045200d7d60ac84dac7b966c66dcea7eb45
conferir() {
    [[ $(systemctl show mapafiis-geo.service -p ActiveState --value) == inactive ]]
    echo "$anterior  enderecos.py" | sha256sum -c -
}
conferir
pasta=$(mktemp -d "$PWD"/ensaio.XXXXXXXX)
install -m 644 "$origem" "$pasta/enderecos.py"
echo "$novo  $pasta/enderecos.py" | sha256sum -c -
for arquivo in geo.py revisar_geo.py main.py municipios.csv; do
    ln -s "$PWD/$arquivo" "$pasta/$arquivo"
done
# Cópia física do ponto de entrada mantém o diretório de importação do ensaio.
install -m 644 geo_pg.py "$pasta/simular.py"
echo "Fila atual"
runuser -u mapafiis_geo -- /usr/bin/python3 -EsB geo_pg.py
echo "Fila proposta"
(cd "$pasta" && runuser -u mapafiis_geo -- /usr/bin/python3 -EsB simular.py)
conferir
cp -p enderecos.py "$pasta/anterior.py"
mv -T "$pasta/enderecos.py" enderecos.py
echo "Versão anterior em $pasta/anterior.py"
echo "$novo  enderecos.py" | sha256sum -c -
echo FII_analisador=$novo
