#!/bin/bash
# Atualização local, sem ligar a unidade nem chamar a Geoapify.
set -euo pipefail
[[ $EUID == 0 && $(hostname -s) == mapafiis-v2-prod-postgis ]]
umask 077
exec 9</var/lib/mapafiis-geo/executar
flock -n 9 || exit 1
cd /opt/mapafiis/geo
servico=mapafiis-geo.service
unidade=/etc/systemd/system/$servico
ocioso() {
    [[ $(systemctl show "$servico" -p ActiveState --value) == inactive ]]
}
ocioso
[[ $(systemctl show "$servico" -p FragmentPath --value) == "$unidade" ]]
[[ -z $(systemctl show "$servico" -p DropInPaths --value) ]]
pasta=$(mktemp -d /root/mapafiis-lote.XXXXXXXX)
cp -p geo_pg.py "$unidade" "$pasta/"
echo "Backup em $pasta"
sed -e 's/<= 25/<= 100/' -e 's/1 a 25/1 a 100/' -e 's/default=25/default=100/' \
    -e 's/for lote in fila:/for lote in fila[:limite]:/' geo_pg.py > "$pasta/novo.py"
sed -e 's/limite 25/limite 100/' -e 's/TimeoutStartSec=10min/TimeoutStartSec=30min/' \
    "$unidade" > "$pasta/novo.service"
echo "132fb5e6a57fcf5d0a274773e1d74f170b9a5729555f47203931a818d1320007  $pasta/novo.py" | sha256sum -c -
echo "36a0c71cb25d8697d6bbcf7000a9ac1de09cc188c9f82d6b7824ecd43535d536  $pasta/novo.service" | sha256sum -c -
reverter() {
    install -m 644 "$pasta/geo_pg.py" geo_pg.py
    install -m 644 "$pasta/$servico" "$unidade"
    systemctl daemon-reload
    echo FII_lote_revertido
}
ocioso
trap reverter EXIT
install -m 644 "$pasta/novo.py" geo_pg.py
runuser -u mapafiis_geo -- /usr/bin/python3 -EsB geo_pg.py --limite 100
install -m 644 "$pasta/novo.service" "$unidade"
systemctl daemon-reload
systemctl show "$servico" -p ExecStart --value | grep -q -- '--limite 100'
ocioso
trap - EXIT
echo FII_lote_100_ok
