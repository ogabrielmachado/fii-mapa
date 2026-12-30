import unittest
from types import SimpleNamespace

from natureza import alerta, classificar, indicadores


class Natureza(unittest.TestCase):
    def test_indicios(self):
        for texto, uso in [("Fazenda X", "rural"), ("Imóveis rurais", "rural"),
                           ("Centro de Distribuição", "logístico"), ("Escritórios", "comercial"),
                           ("Residencial A", "residencial"), ("Galpão", "sem indicação")]:
            self.assertEqual(classificar(texto, ""), uso)

    def test_conflitos(self):
        self.assertEqual(classificar("Loja", "apartamento"), "ambíguo")
        self.assertEqual(classificar("", "próximo ao shopping"), "ambíguo")
        self.assertEqual(classificar("70313_56729", "Matrícula 70.313"), "sem indicação")

    def test_limites(self):
        for area, motivo in [("", "ausente"), ("0", "zero"), ("-1", "negativa"),
                             ("9999999,99", "sem alerta"), ("10000000", "revisar escala")]:
            self.assertEqual(alerta(area), motivo)

    def test_denominador(self):
        def item(nome):
            return SimpleNamespace(Nome_Imovel=nome, Outras_Caracteristicas_Relevantes="",
                                   CNPJ_Fundo_Classe="A")
        dados = indicadores([(item("Loja"), "10"), (item("Loja"), ""), (item("X"), "0")])
        self.assertEqual(dados["comercial"]["percentual_registros"], 66.67)
        self.assertEqual(dados["comercial"]["fundos_distintos"], 1)
        self.assertEqual(dados["comercial"]["revisar_area"], 1)
        self.assertEqual(indicadores([]), {})
