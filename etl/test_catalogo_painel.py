import io
import unittest

from catalogo_painel import gerar


class CatalogoPainel(unittest.TestCase):
    def test_separa_homonimos_e_conflitos_com_estado(self):
        dados = gerar(io.StringIO(
            "codigo_ibge,nome,codigo_uf\n3550308,São Paulo,35\n"
            "2201903,Bom Jesus,22\n4302303,Bom Jesus,43\n"
            "2403502,Espírito Santo,24\n"))
        self.assertEqual(dados, {"sao paulo": "São Paulo · SP",
                                 "bom jesus": None, "espirito santo": None})
