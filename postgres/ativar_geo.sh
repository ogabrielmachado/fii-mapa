#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-hml-postgis ]]
cd /root/mapafiis-geo
sha256sum -c SHA256SUMS
systemctl start postgresql@16-main
runuser -u postgres -- /usr/bin/python3 -I - <<'PY'
import hashlib,json,psycopg
from psycopg.rows import dict_row
with psycopg.connect(host="/var/run/postgresql",dbname="mapafiis",row_factory=dict_row) as db:
    linhas=db.execute('SELECT chave,lat,lon,fonte,precisao,tentativas,bloqueado FROM public.geocodificacoes ORDER BY chave COLLATE "C"').fetchall()
    if hashlib.sha256(json.dumps(linhas,sort_keys=True).encode()).hexdigest()!='fc126494863f8524c67c5ce8cf3dc21e04d5458f3c2385e14f4e448b77a8998b':
        raise SystemExit("Geocodificações divergentes. Interrompido antes do corte.")
PY
id mapafiis_geo >/dev/null 2>&1 || useradd --system --user-group --no-create-home --shell /usr/sbin/nologin mapafiis_geo
runuser -u postgres -- psql -X -d mapafiis <geo.sql
runuser -u postgres -- psql -X -v ON_ERROR_STOP=1 -d mapafiis <<'SQL'
INSERT INTO geo_cota AS c VALUES ('2026-12-25',75),('2026-12-27',35)
ON CONFLICT(dia) DO UPDATE SET usados=greatest(c.usados,excluded.usados);
SQL
dest=/opt/mapafiis/geo
install -d -m 755 "$dest" /var/lib/mapafiis-geo
install -m 644 geo.py geo_pg.py enderecos.py revisar_geo.py main.py municipios.csv "$dest/"
(cd "$dest" && runuser -u mapafiis_geo -- /usr/bin/python3 -EsB geo_pg.py)
install -m 644 mapafiis-geo.{service,path} /etc/systemd/system/
if [[ ! -e /var/lib/mapafiis-geo/executar ]]; then
  install -o ocarun -m 600 /dev/null /var/lib/mapafiis-geo/executar
fi
systemctl daemon-reload
if [[ ! -s /etc/mapafiis/geoapify ]]; then
  read -rs -p 'Chave da Geoapify de homologação (oculta): ' chave
  echo
  [[ $chave =~ ^[a-zA-Z0-9_-]{16,128}$ ]]
  (umask 077; printf '%s' "$chave" > /etc/mapafiis/geoapify)
  unset chave
fi
anterior=$(mktemp ./leitura.anterior.XXXXXXXX)
cp -p /opt/mapafiis/leitura.py "$anterior"
if install -m 644 leitura.py /opt/mapafiis/leitura.py && systemctl restart mapafiis-api &&
   curl -fsS --retry 6 --retry-connrefused http://127.0.0.1:8789/reservas &&
   curl -fsS http://127.0.0.1:8789/saude >/dev/null; then
  systemctl enable mapafiis-geo.path
  systemctl disable --now mapafiis-sync.timer
  echo GEO_PG_OK
else
  cp -p "$anterior" /opt/mapafiis/leitura.py
  systemctl restart mapafiis-api
  exit 1
fi
