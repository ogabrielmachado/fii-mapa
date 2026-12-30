#!/bin/bash
# Instala as duas rotinas de produção sem iniciar um lote manual.
set -Eeuo pipefail
umask 077
export LC_ALL=C TZ=UTC
[[ $EUID == 0 && $(hostname -s) == mapafiis-v2-prod-postgis ]]
exec 9>/run/mapafiis-horarios.lock
flock -n 9
base=/opt/mapafiis
dir=/var/lib/mapafiis-horarios
unidades=/etc/systemd/system
origem=$(dirname "$(realpath "$0")")
verificar() {
    systemctl is-enabled --quiet mapafiis-diario.timer
    for timer in backup diario; do
        systemctl is-active --quiet "mapafiis-$timer.timer"
    done
    curl -fsS --max-time 5 --retry 6 --retry-connrefused http://127.0.0.1:8789/reservas |
    python3 -IB -c 'import sys,json,datetime,zoneinfo
r=json.load(sys.stdin)["rotinas"]
for k,h in [("proximoBackup","05:00:00"),("proximoGeo","05:30:00")]:
    dt=datetime.datetime.fromtimestamp(r[k],zoneinfo.ZoneInfo("America/Sao_Paulo"))
    print("FII_"+k,dt.isoformat())
    assert dt.strftime("%H:%M:%S")==h'
    echo FII_agenda_ok
}
case "$(sha256sum "$base/leitura.py" | cut -d' ' -f1)" in
    c593ef70834acdf47136fd07e33f6d57b06421ff72b3c608a2b4b30b027944b2) verificar; exit ;;
    ac272cc16f0ff644dfa218137963f5be9d66937149f1084f588ec430e02e35cb|e977895f83350d88bde0620504aad45fb942a6c81f13a076717ce0f3bb198ae6) ;;
    *) echo "API inesperada"; exit 1 ;;
esac
systemctl is-active --quiet mapafiis-api
systemctl is-active --quiet mapafiis-backup.timer
systemctl is-enabled --quiet mapafiis-backup.timer
test -s /etc/mapafiis/geoapify
echo "132fb5e6a57fcf5d0a274773e1d74f170b9a5729555f47203931a818d1320007  $base/geo/geo_pg.py" | sha256sum -c -
runuser -u postgres -- psql -XAt -d mapafiis -h /var/run/postgresql -v ON_ERROR_STOP=1 -c "
 SELECT 1 WHERE EXISTS (SELECT FROM pg_proc WHERE oid='public.reservar_geo()'::regprocedure
 AND prosrc LIKE '%WHERE c.usados<1500%') AND EXISTS
 (SELECT FROM pg_constraint WHERE conrelid='public.geo_cota'::regclass
 AND conname='geo_cota_max_1500' AND pg_get_constraintdef(oid) LIKE '%usados <= 1500%')" | grep -qx 1
cd "$(mktemp -d /root/mapafiis-agenda.XXXXXXXX)"
echo "Copia anterior em $PWD"
cat >SHA256SUMS <<'HASH'
77dfb1fbb37e8a64ee108671d18a8984bb34284777ec7761c7fe22894e3d1e06  agenda_geo.py
44349d2895ee8b45052df8c3fe428672dc52cecca04cdab6cf00bba9695b61ff  backup-diario.conf
7c1f2427793839e8457ba109f7122729fbf483cbf2ef23d76eab82bae0fe3196  mapafiis-diario.timer
97f16d5e246c496714dfc84142608daeea40fd60c499a164f7596c78007cc142  mapafiis-diario.service
c593ef70834acdf47136fd07e33f6d57b06421ff72b3c608a2b4b30b027944b2  leitura.py
be5be6b394ae5408938d83e2899f1055b87a331593ed8291b6dcacd4660a66a6  resultado.py
HASH
while read -r hash nome; do
    install -m 644 "$origem/$nome" "$nome"
done <SHA256SUMS
sha256sum -c SHA256SUMS
python3 -IB -m py_compile leitura.py agenda_geo.py resultado.py
cp -p "$base/leitura.py" anterior.py
arquivos=(mapafiis-diario.timer mapafiis-diario.service mapafiis-backup.timer.d/90-agenda.conf)
for nome in geo backup diario; do
    arquivos+=("mapafiis-$nome.service.d/90-agenda.conf")
done
for arq in "${arquivos[@]}"; do test ! -e "$unidades/$arq"; done
for nome in geo backup; do
    unidade=mapafiis-$nome.service
    [[ $(systemctl show "$unidade" -p ActiveState --value) =~ ^(inactive|failed)$ ]]
    dono=mapafiis_geo
    if [[ $nome == backup ]]; then dono=postgres; fi
    test "$(systemctl show "$unidade" -p User --value)" = "$dono"
done
install -d -m 755 "$dir"
for nome in geo backup; do
    unidade=mapafiis-$nome.service
    dono=mapafiis_geo
    if [[ $nome == backup ]]; then dono=postgres; fi
    if [[ ! -e $dir/$nome ]]; then
        instante=$(journalctl -q -u "$unidade" -g '^Finished ' -n 1 -o short-unix --no-pager | awk -F. 'NR==1 {print $1}' || true)
        if [[ ! $instante =~ ^[0-9]+$ ]]; then instante=0; fi
        if [[ $(systemctl show "$unidade" -p Result --value) == success ]]; then
            data=$(systemctl show "$unidade" -p ExecMainExitTimestamp --value)
            if [[ -n $data ]]; then instante=$(date -d "$data" +%s); fi
        fi
        install -m 644 -o "$dono" /dev/null "$dir/$nome"
        touch -d "@$instante" "$dir/$nome"
    fi
    test "$(stat -c %U "$dir/$nome")" = "$dono"
done
for arquivo in "$base/geo/agenda_geo.py" "$base/resultado.py"; do test ! -e "$arquivo"; done
reverter() {
    trap - ERR
    set +e
    systemctl disable --now mapafiis-diario.timer
    for arq in "${arquivos[@]}"; do
        if [[ -f $unidades/$arq ]]; then mv "$unidades/$arq" "${arq//\//_}"; fi
    done
    for arq in "$base/geo/agenda_geo.py" "$base/resultado.py"; do
        if [[ -f $arq ]]; then mv "$arq" "$PWD/$(basename "$arq").retirado"; fi
    done
    install -m 644 anterior.py "$base/leitura.py"
    systemctl daemon-reload
    systemctl restart mapafiis-api mapafiis-backup.timer
    echo FII_verificar_reversao
    exit 1
}
trap 'if [[ $BASHPID == $$ ]]; then reverter; fi' ERR
install -m 644 agenda_geo.py "$base/geo/"
install -m 644 resultado.py "$base/"
install -m 644 mapafiis-diario.timer mapafiis-diario.service "$unidades/"
install -Dm644 backup-diario.conf "$unidades/mapafiis-backup.timer.d/90-agenda.conf"
for nome in backup geo diario; do
    registro=geo
    if [[ $nome == backup ]]; then registro=backup; fi
    {
        echo '[Service]'
        echo "ReadWritePaths=$dir/$registro"
        echo "ExecStopPost=/usr/bin/python3 -IB $base/resultado.py $registro"
        if [[ $nome == geo ]]; then
            echo 'ExecStart='
            echo 'ExecStart=/usr/bin/python3 -EsB agenda_geo.py manual'
        fi
    } >rotina.conf
    install -Dm644 rotina.conf "$unidades/mapafiis-$nome.service.d/90-agenda.conf"
done
systemd-analyze verify --man=no mapafiis-diario.service mapafiis-diario.timer mapafiis-backup.timer mapafiis-geo.service mapafiis-backup.service
install -m 644 leitura.py "$base/leitura.py"
systemctl daemon-reload
systemctl restart mapafiis-api
systemctl restart mapafiis-backup.timer
systemctl enable --now mapafiis-diario.timer
verificar
trap - ERR
