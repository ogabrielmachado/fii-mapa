#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-admin
sha256sum -c SHA256SUMS
systemctl start postgresql@16-main
runuser -u postgres -- psql -X -d mapafiis <administracao.sql
destino=/opt/mapafiis/leitura.py
anterior=$(mktemp ./leitura.anterior.XXXXXXXX)
cp -p "$destino" "$anterior"
install -m 644 revisao_publica.pem /opt/mapafiis/revisao_publica.pem
if install -m 644 leitura.py "$destino" && systemctl restart mapafiis-api &&
   curl -fsS --retry 6 --retry-connrefused http://127.0.0.1:8789/saude >/dev/null &&
   [[ $(curl -sS -o /dev/null -w '%{http_code}' -d '{}' http://127.0.0.1:8789/administracao) == 403 ]]; then
  echo ADMIN_OK
else
  cp -p "$anterior" "$destino"
  systemctl restart mapafiis-api
  exit 1
fi
