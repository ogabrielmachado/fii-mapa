#!/bin/bash
set -euo pipefail
umask 077
[[ $EUID == 0 && $(hostname) == mapafiis-v2-hml-postgis ]]
cd /root/mapafiis-sync
sha256sum -c SHA256SUMS
if ! id mapafiis_sync >/dev/null 2>&1; then
  useradd --system --user-group --no-create-home --shell /usr/sbin/nologin mapafiis_sync
fi
[[ $(id -u mapafiis_sync) != 0 ]]
systemctl start postgresql@16-main
runuser -u postgres -- psql -X -h /var/run/postgresql -d mapafiis <revisoes.sql
install -m 644 revisoes.py /opt/mapafiis/revisoes.py
chave=/etc/mapafiis/revisoes.pem
if [[ ! -e $chave ]]; then
  openssl genpkey -algorithm ED25519 -out "$chave"
fi
cat >/etc/systemd/system/mapafiis-sync.service <<'UNIT'
[Unit]
Description=Revisões geográficas Mapa FIIs HML
After=network-online.target postgresql@16-main.service
Wants=network-online.target

[Service]
Type=oneshot
User=mapafiis_sync
LoadCredential=assinatura.pem:/etc/mapafiis/revisoes.pem
ExecStart=/usr/bin/python3 -IB /opt/mapafiis/revisoes.py
TimeoutStartSec=45
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
UNIT
cat >/etc/systemd/system/mapafiis-sync.timer <<'UNIT'
[Unit]
Description=Consultar revisões de homologação
[Timer]
OnBootSec=2min
OnUnitActiveSec=15min
[Install]
WantedBy=timers.target
UNIT
chmod 644 /etc/systemd/system/mapafiis-sync.{service,timer}
systemctl daemon-reload
systemctl enable mapafiis-sync.timer
printf 'PUBLICA='
openssl pkey -in "$chave" -pubout -outform DER | base64 -w0
echo
