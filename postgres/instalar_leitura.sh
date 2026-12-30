#!/bin/bash
# Uso único no console root de recuperação da VM de homologação.
set -euo pipefail
umask 077
[[ $EUID == 0 && $(hostname) == mapafiis-v2-hml-postgis && $(uname -m) == aarch64 ]]
cd /root/mapafiis-install
sha256sum -c <<'HASHES'
4dcab96c353485a9b7f3919c2762f2875560553469460c821a696b6f16e2d947  cloudflared
d3a46788e273ed8f6d1d84cd0f7f96ba2d1a40e88a0e23b8982a3d0c442c72d3  leitura.py
d59247f4c4994458994acb619c2cce3024e21597c1794eec7f2edc05e3b97db0  leitura.sql
HASHES
for nome in mapafiis_api mapafiis_tunnel; do
    if ! id "$nome" >/dev/null 2>&1; then
        useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "$nome"
    fi
    [[ $(id -u "$nome") != 0 ]]
done
install -d -o root -g mapafiis_tunnel -m 750 /etc/mapafiis
read -rs -p 'Token do túnel de homologação (oculto): ' token
echo
[[ $token =~ ^[A-Za-z0-9_+/=-]{80,}$ ]]
printf '%s' "$token" >/etc/mapafiis/tunnel.token
unset token
chgrp mapafiis_tunnel /etc/mapafiis/tunnel.token
chmod 640 /etc/mapafiis/tunnel.token
systemctl start postgresql@16-main
if ! runuser -u mapafiis_api -- psql -Xw -d mapafiis -c 'SELECT cnpj FROM informes LIMIT 0' >/dev/null 2>&1; then
    runuser -u postgres -- psql -X -h /var/run/postgresql -d mapafiis < leitura.sql
fi
install -d -m 755 /opt/mapafiis
install -m 755 cloudflared /opt/mapafiis/
install -m 644 leitura.py /opt/mapafiis/
for nome in api tunnel; do
    if [[ $nome == api ]]; then
        cmd='/usr/bin/python3 -IB /opt/mapafiis/leitura.py'
    else
        cmd='/opt/mapafiis/cloudflared tunnel --no-autoupdate --protocol quic --edge-ip-version 4 run --token-file /etc/mapafiis/tunnel.token'
    fi
    unit="/etc/systemd/system/mapafiis-$nome.service"
    cat > "$unit" <<UNIT
[Unit]
Description=Mapa FIIs HML $nome
After=network-online.target postgresql@16-main.service
Wants=network-online.target

[Service]
User=mapafiis_$nome
ExecStart=$cmd
Restart=on-failure
RestartSec=10
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
CapabilityBoundingSet=
UMask=0077

[Install]
WantedBy=multi-user.target
UNIT
    chmod 644 "$unit"
done
systemctl daemon-reload
systemctl enable mapafiis-api mapafiis-tunnel
systemctl start mapafiis-api
status=$(curl --retry 5 --retry-connrefused -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8789/historico/ZZZZ999)
[[ $status == 404 ]]
echo MAPAFIIS_API_OK
