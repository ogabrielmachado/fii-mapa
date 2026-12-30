#!/bin/bash
# Ajusta o nome local na VM existente. Não altera rede, tokens ou bucket.
set -Eeuo pipefail
umask 077
antigo=mapafiis-v2-hml-postgis
novo=mapafiis-v2-prod-postgis
[[ $EUID == 0 && $(hostname -s) == "$antigo" ]]
cd /root
exec 9>/run/mapafiis-horarios.lock
flock -n 9
for rotina in cvm backup diario geo; do
    estado=$(systemctl show "mapafiis-$rotina.service" -p ActiveState --value)
    [[ $estado == inactive || $estado == failed ]] || { echo "Aguarde o término de $rotina"; exit 1; }
done
pasta=$(mktemp -d /root/mapafiis-nome.XXXXXXXX)
echo "Cópia anterior em $pasta"
arquivos=(/etc/hosts /etc/hostname /etc/systemd/system/mapafiis-*.{service,timer,path}
    /opt/mapafiis/{backup.py,ensaio.sh,leitura.py,revisoes.py}
    /opt/mapafiis/geo/{geo_pg.py,agenda_geo.py}
    /opt/mapafiis/cvm/{snapshot.py,snapshot_pg.py})
for f in /opt/mapafiis/{backup.py,geo/geo_pg.py,geo/agenda_geo.py} /etc/systemd/system/mapafiis-{cvm.service,geo.service,geo.path,diario.service}; do
    grep -Fq "$antigo" "$f"
done
for f in "${arquivos[@]}"; do
    [[ -f "$f" ]] || continue
    [[ ! -L "$f" ]]
    cp -a --parents "$f" "$pasta/"
done
config=/etc/cloud/cloud.cfg.d/99-mapafiis-hostname.cfg
[[ ! -e "$config" && ! -L "$config" ]]
reverter(){
    trap - ERR
    set +e
    for f in "${arquivos[@]}"; do
        if [[ -f "$pasta$f" ]]; then cp -a "$pasta$f" "$f"; fi
    done
    if [[ -e "$config" ]]; then mv "$config" "$pasta/"; fi
    hostnamectl set-hostname "$antigo"
    systemctl daemon-reload
    echo "Falha. Confira a reversão e a cópia em $pasta"
    exit 1
}
trap reverter ERR
for f in "${arquivos[@]}"; do
    [[ -f "$pasta$f" && "$f" != /etc/hostname ]] || continue
    sed -i -e "s/$antigo/$novo/g" -e 's/homologação/produção/g' -e 's/\bHML\b/PROD/g' "$f"
done
if [[ -d /etc/cloud/cloud.cfg.d ]]; then
    printf 'preserve_hostname: true\n' >"$config"
fi
hostnamectl set-hostname "$novo"
systemctl daemon-reload
test "$(hostname -s)" = "$novo"
for f in /opt/mapafiis/{backup.py,geo/geo_pg.py,geo/agenda_geo.py} /etc/systemd/system/mapafiis-{cvm.service,geo.service,geo.path,diario.service}; do
    grep -Fq "$novo" "$f"
done
systemd-analyze verify --man=no mapafiis-{cvm,geo,diario,backup}.service
trap - ERR
echo FII_nome_prod_ok
