#!/bin/bash
# Executar de uma cópia verificada em /root, junto a leitura.py e mapa.sql.
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-mapa
sha256sum -c <<'HASHES'
f6c7f0c70e19314deb2f499af84721aee0a76baaea60989f39006cb330a0b795  leitura.py
4cb823f8b77de48fb6529c2db7bb48375c55a7d0e389b0c221b0884013487641  mapa.sql
HASHES
systemctl start postgresql@16-main
runuser -u postgres -- psql -X -h /var/run/postgresql -d mapafiis <mapa.sql
destino=/opt/mapafiis/leitura.py
cp -p "$destino" leitura.anterior
install -m 644 leitura.py "$destino"
if systemctl restart mapafiis-api && curl -fsS --retry 6 --retry-connrefused http://127.0.0.1:8789/carteira/11.728.688%2F0001-47 | python3 -c 'import json,sys; assert json.load(sys.stdin)["itens"]'; then
    curl -fsS -d '{"bbox":[-74,-34,-28,6],"pontos":[],"pagina":1}' http://127.0.0.1:8789/mapa
    echo MAPA_OK
else
    cp -p leitura.anterior "$destino"
    systemctl restart mapafiis-api
    exit 1
fi
