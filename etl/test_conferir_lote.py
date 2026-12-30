import unittest

from conferir_lote import resumir


class TestLote(unittest.TestCase):
    ponto = dict(chave="Av. Paulista, 100, São Paulo/SP", precisao="Edificação",
                 lat=-23, lon=-46, n=3)

    def test_distingue_grupos_chaves_e_participacoes(self):
        outra = dict(self.ponto, chave="Avenida Paulista, 100, Sao Paulo/SP", n=2)
        ausente = dict(self.ponto, chave="Rua A, 10, Recife/PE",
                       lat=None, lon=None, precisao="Sem confirmação")
        self.assertEqual(resumir([self.ponto, outra, ausente]),
                         {"Edificação": (1, 2, 5), "Sem confirmação": (1, 1, 3)})

    def test_rejeita_divergencias(self):
        for mudanca in (dict(lat=None), dict(lon=181), dict(lat=-21),
                        dict(precisao="Falha técnica"), dict(chave="")):
            with self.subTest(mudanca=mudanca), self.assertRaises(ValueError):
                resumir([self.ponto, dict(self.ponto, **mudanca)])
