"""Contrato de leitura. Executar em postgres com python -m unittest test_pontos."""
import unittest
from unittest.mock import MagicMock

from leitura import mapa, pontos


class Pontos(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.db.execute.return_value.fetchone.return_value = {"carga": "a"}
        self.db.execute.return_value.fetchall.return_value = []
        self.caixa = [-74, -34, -28, 6]

    def test_rejeita_antes_do_banco(self):
        for filtro in ({"bbox": None}, {"bbox": []}, {"bbox": [0, False, 2, 4]},
                       {"bbox": [0, 0, 0, 1]}, {"bbox": [0, 0, float("nan"), 1]},
                       {"ticker": "A"}, {"tipo": []}, {"q": "a"*101}, {"pagina": 2}):
            with self.subTest(filtro=filtro):
                self.assertEqual(pontos(self.db, {"bbox": self.caixa, **filtro})[0], 400)
        self.db.execute.assert_not_called()

    def test_parametros(self):
        dados = dict(bbox=self.caixa, q=" d'Oeste ", ticker="abcd11")
        self.assertEqual(pontos(self.db, dados), (200, dict(carga="a", pontos=[])))
        sql, valores = self.db.execute.call_args.args
        self.assertNotIn("d'Oeste", sql)
        self.assertEqual(list(valores.values()), self.caixa + [None, "abcd11", "d'Oeste"])
        self.assertIn("%(p7)s", sql)

    def test_limite(self):
        for n, status in [(900, 200), (901, 422)]:
            self.db.execute.return_value.fetchall.return_value = [{}]*n
            codigo, resposta = pontos(self.db, dict(bbox=self.caixa))
            self.assertEqual(codigo, status)
            self.assertEqual("pontos" in resposta, n == 900)

    def test_carga_alterada(self):
        self.assertEqual(mapa(self.db, dict(carga="b", bbox=self.caixa, pagina=1))[0], 409)
        self.assertEqual(mapa(self.db, dict(carga="a", bbox=self.caixa, pagina=1)), (200, []))
