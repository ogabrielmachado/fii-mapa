import os
import unittest
from unittest.mock import patch

import pandas as pd
import main as m


class Sync(unittest.TestCase):
    def test_revisoes(self):
        geral = pd.DataFrame([["A", "2025", 1, "F"], ["A", "2026", 1, "F"],
                              ["A", "2026", 2, "F"]], columns=m.CHAVE + ["Nome_Fundo_Classe"])
        ativos = geral[m.CHAVE].assign(Area=["1", "2", "3"])
        _, atuais, hist = m.carteiras([(geral, ativos)])
        self.assertEqual(atuais.Area.tolist(), [3])
        self.assertEqual(hist.area.tolist(), [1, 3])

    @patch.dict(os.environ, GEOAPIFY_API_KEY="teste")
    @patch.object(m.HTTP, "get")
    def test_geocodificacao(self, get):
        response = get.return_value
        response.status_code = 200
        item = dict(country_code="br", datasource={"sourcename": "openstreetmap"},
                    result_type="building", rank={"confidence": 0.95}, lat=-23, lon=-46)
        response.json.return_value = {"results": [dict(item, result_type="street"),
                                                  dict(item, lat=40), dict(item, country_code="ar"),
                                                  dict(item, rank={"confidence": 0.2})]}
        self.assertEqual(m.geocode("Rua"), (None, None))
        response.json.return_value = {"results": [item]}
        self.assertEqual(m.geocode("Rua"), (-23, -46))
        response.status_code = 429
        with self.assertRaises(m.CotaEsgotada):
            m.geocode("Rua")

class Endereco(unittest.TestCase):
    def test_andares_compartilham_ponto_sem_perder_identidade(self):
        a = "Avenida Paulista, 1728, São Paulo/SP (14º ANDAR)"
        b = a.replace("14º", "3º")
        self.assertEqual(m.chave_geo(a), "avenida paulista, 1728, são paulo, sp")
        self.assertEqual(m.chave_geo(a), m.chave_geo(b))
        self.assertNotEqual(m.normalizar(a), m.normalizar(b))
        self.assertNotEqual(m.chave_geo(a), m.chave_geo(a.replace("1728", "37")))
