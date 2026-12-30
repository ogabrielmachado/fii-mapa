#!/bin/bash
set -euo pipefail
exec >/dev/console 2>&1
trap 'echo "MAPAFIIS_FAIL line=$LINENO"' ERR
echo MAPAFIIS_START
export DEBIAN_FRONTEND=noninteractive
systemctl disable --now ssh.socket ssh.service || true
apt-get -o Acquire::Retries=4 update -qq
apt-get -o Acquire::Retries=4 install -y -qq postgresql-16 postgresql-16-postgis-3 python3-venv python3-psycopg python3-pandas python3-requests python3-dotenv
systemctl enable --now postgresql
pg_isready
cd /var/lib/postgresql
runuser -u postgres -- createdb mapafiis
runuser -u postgres -- psql -X -v ON_ERROR_STOP=1 -d mapafiis <<'SQL'
#SQL_FILES
SQL
python3 -c 'import pandas,requests,dotenv,psycopg'
echo MAPAFIIS_READY
