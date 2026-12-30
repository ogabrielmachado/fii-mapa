"""Confere a segunda chamada sem SDK, credenciais ou acesso à VM."""
import importlib.util
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

raiz = Path(__file__).resolve().parents[1]


class Conferencia(unittest.TestCase):
    def test_apenas_leitura_apos_sucesso(self):
        for status in [0, 1, 2]:
            enviar = Mock(side_effect=[status, 0])
            sdk = SimpleNamespace(POSTGRES=raiz/"postgres", conectar=lambda: (), enviar=enviar)
            spec = importlib.util.spec_from_file_location("rodada", raiz/"scripts/rodada_oci.py")
            modulo = importlib.util.module_from_spec(spec)
            with patch.dict("sys.modules", diagnostico_oci=sdk):
                spec.loader.exec_module(modulo)
            self.assertEqual(modulo.executar("disparar"), status)
            self.assertEqual(enviar.call_count, 1 if status else 2)
            if not status:
                conferir = enviar.call_args.args[0]
                self.assertLessEqual(len(conferir.encode()), 4096)
                self.assertNotIn("disparar", conferir)
                self.assertNotIn("rodada_geo.sh", conferir)
                self.assertIn("Franquia indisponível", conferir)
                subprocess.run(["bash", "-n"], input=conferir, text=True, check=True)
