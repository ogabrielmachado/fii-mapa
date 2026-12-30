#!/bin/bash
# Atualização local, sem ligar a unidade nem chamar a Geoapify.
set -euo pipefail
[[ $EUID == 0 && $(hostname -s) == mapafiis-v2-hml-postgis ]]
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
echo "6061bf6026f43cc602cc7e3de705bb29a0bc0df6e9ebe5fce05f27452165f4ea  $pasta/novo.py" | sha256sum -c -
echo "311f56dc7dd6165417ddf6f8cb7f75aaa2f71392ddefb8566c755ea593e3980d  $pasta/novo.service" | sha256sum -c -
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
