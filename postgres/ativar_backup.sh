#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && $(hostname) == mapafiis-v2-prod-postgis ]]
cd /root/mapafiis-backup
sha256sum -c SHA256SUMS
install -m 644 backup.py ensaio.sh /opt/mapafiis/
cat >/etc/systemd/system/mapafiis-backup.service <<'UNIT'
[Unit]
Description=Backup verificado do Mapa FIIs PROD
After=network-online.target postgresql@16-main.service
Wants=network-online.target
Requires=postgresql@16-main.service
Requires=mapafiis-backup-deps.service
After=mapafiis-backup-deps.service
[Service]
Type=oneshot
User=postgres
ExecStart=/opt/mapafiis/backup-env/bin/python -IB /opt/mapafiis/backup.py
PrivateTmp=yes
ProtectHome=yes
ProtectSystem=strict
NoNewPrivileges=yes
TimeoutStartSec=20min
UMask=0077
UNIT
cat >/etc/systemd/system/mapafiis-backup.timer <<'UNIT'
[Unit]
Description=Backup diário do Mapa FIIs PROD
[Timer]
OnBootSec=5min
OnCalendar=*-*-* 07:05:00 UTC
Persistent=true
[Install]
WantedBy=timers.target
UNIT
cat >/etc/systemd/system/mapafiis-backup-deps.service <<'UNIT'
[Unit]
Description=Preparar SDK OCI para backup
ConditionPathExists=!/opt/mapafiis/backup-env/.pronto
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -m venv /opt/mapafiis/backup-env
ExecStart=/opt/mapafiis/backup-env/bin/pip install --no-cache-dir oci==2.195.1
ExecStart=/usr/bin/touch /opt/mapafiis/backup-env/.pronto
RemainAfterExit=yes
UNIT
systemctl daemon-reload
systemctl enable mapafiis-backup.timer
echo BACKUP_OK
