#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-geo
sha256sum -c SHA256SUMS
systemctl start postgresql@16-main
runuser -u postgres -- /usr/bin/python3 -IB -c "$(cat importar_geo.py)" <geo.json
destino=/opt/mapafiis/leitura.py
cp -p "$destino" leitura.anterior
install -m 644 leitura.py "$destino"
if systemctl restart mapafiis-api && curl -fsS --retry 6 --retry-connrefused -d '{"bbox":[-47,-24,-46,-23],"pagina":1}' http://127.0.0.1:8789/mapa | python3 -c 'import json,sys; assert len(json.load(sys.stdin))==22'; then
    echo GEO_OK
else
    cp -p leitura.anterior "$destino"
    systemctl restart mapafiis-api
    exit 1
fi
