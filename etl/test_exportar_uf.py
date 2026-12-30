import hashlib
import io
import unittest

from exportar_uf import exportar


class ExportarUF(unittest.TestCase):
    def test_chave_exata_e_nome_do_catalogo(self):
        csv = io.StringIO("codigo_ibge,nome,codigo_uf\n3550308,São Paulo,35\n")
        chave = "rua a, 12, sao paulo"
        dados = exportar(csv, [chave, chave, None, chave + "/SP"])
        self.assertEqual(dados, {hashlib.sha256(chave.encode()).hexdigest(): "São Paulo · SP"})
        csv.seek(0)
        with self.assertRaises(ValueError):
            exportar(csv, [])
