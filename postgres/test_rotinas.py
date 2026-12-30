import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class Rotinas(unittest.TestCase):
    def executar(self, caso):
        with tempfile.TemporaryDirectory() as pasta:
            for nome, comando in {
                "hostname": 'echo mapafiis-v2-prod-postgis',
                "sha256sum": """
case "$CASO:$1" in
    pontos*:*leitura.py) echo ac272cc16f0ff644dfa218137963f5be9d66937149f1084f588ec430e02e35cb ;;
    *) echo hash ;;
esac
""",
                "curl": """
case "$CASO:$*" in
    fora:*/saude) exit 7 ;;
    pontos_erro:*/pontos) exit 1 ;;
    pontos:*/pontos) echo '{"carga":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","pontos":[{"lat":-23,"lon":-46,"registros":2}]}' ;;
    *) echo '{"reservas":85}' ;;
esac
""",
                "systemctl": """
case "$1:$2:$4" in
    is-enabled:--quiet:*) test "$CASO" != desligado ;;
    show:multi-user.target:ActiveState) if [ "$CASO" = manutencao ]; then echo inactive; else echo active; fi ;;
    show:*:ActiveState) if [ "$CASO" = inativo ]; then echo inactive; else echo active; fi ;;
    show:*:NextElapseUSecRealtime) if [ "$CASO" != sem_data ]; then echo Mon; fi ;;
    show:mapafiis-backup.service:Result) if [ "$CASO" = erro ]; then echo failed; else echo success; fi ;;
    show:*:Result) echo success ;;
esac
""",
                "psql": """
test "$PGOPTIONS" = '-c default_transaction_read_only=on -c statement_timeout=10000' || exit 2
[ "$CASO" != fora ] || exit 2
if [ "$CASO" != vazio ]; then echo FII_publicacao_utc=2026-12-26; fi
if [ "$CASO" = cota ]; then echo FII_cota_1500=pendente; else echo FII_cota_1500=ok; fi
""",
            }.items():
                arquivo = Path(pasta) / nome
                arquivo.write_text("#!/bin/sh\n" + comando)
                arquivo.chmod(0o700)
            resultado = subprocess.run(
                ["sh", Path(__file__).with_name("conferir_rotinas.sh")],
                env={"PATH": pasta + os.pathsep + os.defpath, "CASO": caso},
                capture_output=True, text=True,
            )
            self.saida = resultado.stdout
            return resultado.returncode

    def test_diagnostico(self):
        self.assertEqual(self.executar("ok"), 0)
        for caso in ("cota", "manutencao", "inativo", "desligado", "sem_data", "erro", "vazio"):
            with self.subTest(caso=caso):
                self.assertEqual(self.executar(caso), 1)


    def test_pontos(self):
        self.assertEqual(self.executar("pontos"), 0)
        self.assertNotEqual(self.executar("pontos_erro"), 0)

    def test_banco_e_api_fora(self):
        self.assertEqual(self.executar("fora"), 1)
        for trecho in ("FII_saude_curl=7", "FII_publicacao_utc=indisponivel",
                       "FII_mapafiis-tunnel.service=", "FII_api_sha256="):
            self.assertIn(trecho, self.saida)
