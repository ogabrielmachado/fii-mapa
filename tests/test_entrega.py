"""Confere o pacote a partir das fontes, sem contatar os serviços."""
import hashlib
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parents[1]


class Entrega(unittest.TestCase):
    def test_referencias_locais(self):
        paginas = [RAIZ / "README.md", *RAIZ.glob("*/README.md"), *RAIZ.glob("docs/*.md")]
        for pagina in paginas:
            for link in re.findall(r'\]\(([^)]+)\)', pagina.read_text()):
                destino = urlsplit(link)
                if not destino.scheme and destino.path:
                    self.assertTrue((pagina.parent / destino.path).exists(), f"{pagina.name} → {link}")

    def test_instalador_local(self):
        pasta = RAIZ / "postgres"
        script = (pasta / "instalar_agenda.sh").read_text()
        arquivos = re.findall(r"^([a-f0-9]{64})  ([\w.-]+)$", script, re.M)
        self.assertEqual(len(arquivos), 6)
        for digest, arquivo in arquivos:
            self.assertEqual(hashlib.sha256((pasta / arquivo).read_bytes()).hexdigest(), digest, arquivo)
        for nome in ("instalar_agenda.sh", "atualizar_analisador.sh"):
            self.assertNotIn("raw.githubusercontent.com", (pasta / nome).read_text())

    def test_agenda_cvm(self):
        timer = (RAIZ / "postgres/mapafiis-cvm.timer").read_text()
        self.assertEqual(re.findall("^OnCalendar=(.*)$", timer, re.M),
                         ["Mon *-*-* 07:00:00 America/Sao_Paulo"])
