"""Ensaio do instalador sem tocar no serviço ou consultar a Geoapify."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


class AtualizarLote(unittest.TestCase):
    def simular(self, falha):
        raiz = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / "executar").touch()
            script = (raiz / "postgres/atualizar_lote_100.sh").read_text()
            for caminho in ("/opt/mapafiis/geo", "/etc/systemd/system", "/var/lib/mapafiis-geo", "/root"):
                script = script.replace(caminho, tmp)
            script = script.replace("$EUID == 0", "1 == 1")
            novo = (raiz / "etl/geo_pg.py").read_text()
            anterior = novo.replace("100", "25").replace("fila[:limite]", "fila")
            novo_servico = (raiz / "postgres/mapafiis-geo.service").read_text()
            antigo = novo_servico.replace("100", "25").replace("30min", "10min")
            programa = pasta / "geo_pg.py"
            unidade = pasta / "mapafiis-geo.service"
            programa.write_text(anterior)
            unidade.write_text(antigo)
            for nome, corpo in {
                "hostname": "echo mapafiis-v2-prod-postgis",
                "runuser": 'test "$*" = "-u mapafiis_geo -- /usr/bin/python3 -EsB geo_pg.py --limite 100"',
                "systemctl": """case "$4" in
                    FragmentPath) echo "$PWD/mapafiis-geo.service" ;;
                    ActiveState) echo inactive ;;
                    ExecStart) test "$FALHA" = 0 && grep ExecStart mapafiis-geo.service ;;
                    DropInPaths) exit 0 ;;
                    *) test "$1" = daemon-reload ;;
                esac""",
            }.items():
                arquivo = pasta / nome
                arquivo.write_text("#!/bin/sh\n" + corpo)
                arquivo.chmod(0o700)
            r = subprocess.run(["bash", "-c", script], cwd=tmp, capture_output=True,
                               env={"PATH": tmp + os.pathsep + os.defpath, "FALHA": str(int(falha))})
            self.assertEqual(r.returncode == 0, not falha, r.stderr)
            self.assertIn(b"FII_lote_revertido" if falha else b"FII_lote_100_ok", r.stdout)
            self.assertEqual(programa.read_text(), anterior if falha else novo)
            self.assertEqual(unidade.read_text(), antigo if falha else novo_servico)

    def test_atualizar(self):
        self.simular(False)

    def test_reverter(self):
        self.simular(True)
