#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-indicadores
sha256sum -c SHA256SUMS
systemctl start postgresql@16-main
runuser -u postgres -- psql -X -d mapafiis <indicadores.sql
destino=/opt/mapafiis/leitura.py
anterior=$(mktemp ./leitura.anterior.XXXXXXXX)
cp -p "$destino" "$anterior"
verificar(){
  curl -fsS --retry 6 --retry-connrefused "http://127.0.0.1:8789/$1" |
    python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["fundos"]>0 and ("pendentes" in d)==(sys.argv[1]=="indicadores")' "$1"
}
if install -m 644 leitura.py "$destino" && systemctl restart mapafiis-api &&
   verificar saude && verificar indicadores; then
  echo INDICADORES_OK
else
  cp -p "$anterior" "$destino"
  systemctl restart mapafiis-api
  exit 1
fi
