"""Ensaio isolado do instalador com serviço, arquivos e identidade simulados."""
import fcntl
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

RAIZ = Path(__file__).resolve().parents[1]


class Instalador(unittest.TestCase):
    def executar(self, caso):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            geo = pasta / "geo"
            geo.mkdir()
            antes = b"original"
            destino = geo / "enderecos.py"
            destino.write_bytes(antes)
            (geo / "geo_pg.py").touch()
            (pasta / "executar").touch()
            script = (RAIZ / "postgres/atualizar_analisador.sh").read_text()
            script = script.replace("$EUID == 0", "1 == 1").replace("/opt/mapafiis/geo", str(geo))
            script = script.replace("/var/lib/mapafiis-geo", str(pasta))
            script = script.replace("fb0ed2c19d189a3b910b7b3e8b80846a173a0fbbb567db43b12f46fed0931ac3",
                                    hashlib.sha256(antes).hexdigest())
            novo = pasta / "entrada.py"
            novo.write_bytes(b"erro" if caso == "adulterado" else (RAIZ / "etl/enderecos.py").read_bytes())
            (pasta / "instalar.sh").write_text(script.replace("/../etl/enderecos.py", "/entrada.py"))
            for nome, acao in {
                "hostname": "echo mapafiis-v2-prod-postgis",
                "systemctl": "echo active" if caso == "ocupado" else "echo inactive",
                "runuser": 'echo "$@" >> "$LOG"; test "$CASO" != falha',
            }.items():
                caminho = pasta / nome
                caminho.write_text("#!/bin/sh\n"+acao+"\n")
                caminho.chmod(0o700)
            log = pasta / "log"
            if caso == "rodada":
                trava = os.open(pasta, os.O_RDONLY)
                self.addCleanup(os.close, trava)
                fcntl.flock(trava, fcntl.LOCK_EX)
            resultado = subprocess.run(["bash", "instalar.sh"], cwd=pasta, capture_output=True,
                env=dict(PATH=tmp+os.pathsep+os.defpath, CASO=caso, LOG=str(log), NOVO=str(novo)))
            self.assertEqual(resultado.returncode == 0, caso == "sucesso", resultado.stderr)
            self.assertEqual(destino.read_bytes(), novo.read_bytes() if caso == "sucesso" else antes)
            if log.exists():
                self.assertNotIn("--executar", log.read_text())
            if caso == "sucesso":
                self.assertEqual(len(log.read_text().splitlines()), 2)
                self.assertEqual(next(geo.glob("ensaio.*/anterior.py")).read_bytes(), antes)

    def test_instalacao_e_bloqueios(self):
        for caso in ("sucesso", "ocupado", "rodada", "adulterado", "falha"):
            with self.subTest(caso=caso):
                self.executar(caso)
