#!/bin/bash
# Executar de uma cópia verificada em /root, junto a leitura.py e carteira.sql.
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-carteira
sha256sum -c <<'HASHES'
63d4fc81e878a3175c9362c2d701519ddd445a1073d10e958e18ee68c286f920  leitura.py
0237867abce8b4f61c5518ff15b98c9a665699a596013f51ddf1686d92e23762  carteira.sql
HASHES
systemctl start postgresql@16-main
runuser -u postgres -- psql -X -h /var/run/postgresql -d mapafiis <carteira.sql
destino=/opt/mapafiis/leitura.py
cp -p "$destino" leitura.anterior
install -m 644 leitura.py "$destino"
if systemctl restart mapafiis-api && curl -fsS --retry 6 --retry-connrefused http://127.0.0.1:8789/carteira/11.728.688%2F0001-47 | python3 -c 'import json,sys; assert json.load(sys.stdin)["itens"]'; then
    echo CARTEIRA_OK
else
    cp -p leitura.anterior "$destino"
    systemctl restart mapafiis-api
    exit 1
fi
