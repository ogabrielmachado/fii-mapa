#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-fundo
sha256sum -c SHA256SUMS
systemctl start postgresql@16-main
runuser -u postgres -- psql -X -d mapafiis <mapa.sql
destino=/opt/mapafiis/leitura.py
cp -p "$destino" leitura.anterior
install -m 644 leitura.py "$destino"
verificar(){
  curl -fsS --retry 6 --retry-connrefused -d "$1" http://127.0.0.1:8789/catalogo |
    python3 -c 'import json,sys; assert json.load(sys.stdin)'
}
if systemctl restart mapafiis-api &&
   verificar '{"rota":"fundos","q":""}' &&
   verificar '{"rota":"tipos"}' &&
   verificar '{"rota":"imoveis","pagina":1,"bbox":[-180,-90,180,90]}' &&
   curl -fsS http://127.0.0.1:8789/fundo/HGLG11 | python3 -c 'import json,sys; f=json.load(sys.stdin); assert f["historico"][-1]["total_imoveis"]==len(f["carteira"])'; then
  echo FUNDO_OK
else
  cp -p leitura.anterior "$destino"
  systemctl restart mapafiis-api
  exit 1
fi
