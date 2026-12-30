"""Testa o disparo em diretório temporário, sem provedor ou systemd real."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


class Disparo(unittest.TestCase):
    def executar(self, *args, usados=0, cota="ok", estado="inactive", backup="inactive", proximo="@4102444800", uptime=700, janela=None):
        with TemporaryDirectory() as temp:
            pasta = Path(temp)
            alvo = pasta / "executar"
            alvo.touch()
            script = Path(__file__).with_name("lote_geo.sh").read_text()
            script = script.replace("/var/lib/mapafiis-geo/executar", str(alvo))
            (pasta / "uptime").write_text(f"{uptime}.00 0.00\n")
            script = script.replace("/proc/uptime", str(pasta / "uptime"))
            (pasta / "lote.sh").write_text(script)
            (pasta / "conferir_rotinas.sh").write_text(
                f"echo FII_cota_1500={cota}\necho FII_geo_estado={estado}\necho FII_reservas={usados}")
            for nome, corpo in {
                "hostname": "echo mapafiis-v2-prod-postgis",
                "id": "echo ocarun",
                "touch": 'echo disparo >> chamadas',
                "sleep": "exit 0",
                "date": """case "$2" in
                    +%F) echo 2026-12-29 ;;
                    +%H%M) echo 1230 ;;
                    *) exec /usr/bin/date "$@" ;;
                esac""",
                "systemctl": """case "$2" in
                    mapafiis-backup.timer) echo "$PROXIMO"; exit ;;
                    mapafiis-backup.service) echo "$BACKUP"; exit ;;
                esac
                case "$4" in
                    ActiveState) echo inactive ;;
                    *) if [ -e chamadas ]; then echo 2; else echo 1; fi ;;
                esac""",
            }.items():
                arq = pasta / nome
                arq.write_text("#!/bin/sh\n"+corpo)
                arq.chmod(0o700)
            r = subprocess.run(["bash", "lote.sh", *args], cwd=pasta, capture_output=True,
                               env={**(janela or {}), "PROXIMO": proximo, "BACKUP": backup, "PATH": temp+os.pathsep+os.defpath}, text=True)
            gravado = pasta / "chamadas"
            return r.returncode, gravado.read_text().count("disparo") if gravado.exists() else 0

    def test_simulacao(self):
        self.assertEqual(self.executar(), (0, 0))

    def test_bloqueios(self):
        for caso in (dict(usados=1500), dict(usados=1501), dict(cota="pendente"),
                     dict(estado="active"), dict(usados="invalido")):
            self.assertEqual(self.executar("--saldo-confirmado", "100", **caso), (1, 0))
        self.assertEqual(self.executar("--saldo-confirmado", "99"), (1, 0))

    def test_backup(self):
        import time
        for caso in (dict(uptime=305), dict(backup="activating"),
                     dict(proximo="@"+str(int(time.time())+1200)), dict(proximo=""),
                     dict(proximo="invalido")):
            with self.subTest(caso=caso):
                self.assertEqual(self.executar("--saldo-confirmado", "100", **caso), (1, 0))

    def test_uma_unica_solicitacao(self):
        self.assertEqual(self.executar("--saldo-confirmado", "100", usados=1499), (0, 1))

    def test_base_de_rodada(self):
        args = ("--saldo-confirmado", "100")
        janela = dict(DIA_GEO="2026-12-29", BASE_GEO="100")
        self.assertEqual(self.executar(*args, usados=100, janela=janela), (0,1))
        self.assertEqual(self.executar(*args, usados=101, janela=janela), (1,0))
        janela["DIA_GEO"] = "2026-12-28"
        self.assertEqual(self.executar(*args, usados=100, janela=janela), (1,0))
