#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-cvm
sha256sum -c SHA256SUMS
id ocarun >/dev/null
dest=/opt/mapafiis/cvm
install -d -o root -g root -m 755 "$dest"
install -o root -g root -m 644 main.py audit.py snapshot.py snapshot_pg.py "$dest/"
install -o root -g root -m 644 mapafiis-cvm.{service,timer} /etc/systemd/system/
systemctl daemon-reload
systemctl enable mapafiis-cvm.timer
echo CVM_OK
