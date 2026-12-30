import unittest
from unittest.mock import Mock, patch

from conferir_mapa import conferir, mapa


def pagina(origem, chave, mais=False):
    resposta = Mock(headers={"x-mapa-origem": origem})
    resposta.json.return_value = {"itens": [{"id": chave, "lat": -23, "lon": -46}], "mais": mais}
    return resposta


class TestMapa(unittest.TestCase):
    @patch("conferir_mapa.requests.get")
    def test_paginas_e_ordem(self, get):
        get.side_effect = [pagina("oci", 1, True), pagina("oci", 2),
                           pagina("oci", 2, True), pagina("oci", 1)]
        self.assertTrue(conferir())
        self.assertEqual(get.call_args_list[1].kwargs["params"]["pagina"], 2)
        self.assertIn("bbox", get.call_args.kwargs["params"])

    @patch("conferir_mapa.requests.get")
    def test_fallback(self, get):
        get.return_value = pagina("d1", 1)
        with self.assertRaisesRegex(ValueError, "Origem"):
            mapa({"localizados": 1})

    @patch("conferir_mapa.requests.get")
    def test_repeticao(self, get):
        get.side_effect = [pagina("oci", 1, True), pagina("oci", 1)]
        with self.assertRaisesRegex(ValueError, "repetida"):
            mapa({"localizados": 1})

    @patch("conferir_mapa.requests.get")
    def test_mesma_contagem_coordenada_diferente(self, get):
        outra = pagina("oci", 1)
        outra.json.return_value["itens"][0]["lat"] = -22
        get.side_effect = [pagina("oci", 1), outra]
        self.assertFalse(conferir())

    @patch("conferir_mapa.requests.get")
    def test_preservacao_entre_lotes(self, get):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as pasta:
            ref = Path(pasta) / "antes.json"
            get.return_value = pagina("oci", "a")
            self.assertTrue(conferir(salvar=ref))
            with self.assertRaises(FileExistsError):
                conferir(salvar=ref)
            get.side_effect = [pagina("oci", "a", True), pagina("oci", "b")] * 2
            self.assertTrue(conferir(referencia=ref))
            get.side_effect = None
            get.return_value = pagina("oci", "b")
            self.assertFalse(conferir(referencia=ref))
            alterada = pagina("oci", "a")
            alterada.json.return_value["itens"][0]["lat"] = -20
            get.return_value = alterada
            self.assertFalse(conferir(referencia=ref))


class TestCompactos(unittest.TestCase):
    @patch("conferir_mapa.requests.get")
    def test_resumo_e_detalhes_na_mesma_carga(self, get):
        for lat, ok in [(-23, True), (-22, False)]:
            resposta = pagina("oci", 1)
            resposta.json.return_value = dict(carga="a"*64, total=1,
                                               pontos=[dict(lat=lat, lon=-46, registros=1)])
            get.side_effect = [resposta, pagina("oci", 1), pagina("oci", 1)]
            self.assertEqual(conferir(compactos=True), ok)
            for chamada in get.call_args_list[-2:]:
                self.assertEqual(chamada.kwargs["params"]["carga"], "a"*64)

    @patch("conferir_mapa.requests.get")
    def test_resumo_duplicado(self, get):
        resposta = pagina("oci", 1)
        resposta.json.return_value = dict(carga="b"*64, total=2,
                                          pontos=[dict(lat=-23, lon=-46, registros=1)]*2)
        get.return_value = resposta
        with self.assertRaisesRegex(ValueError, "repetido"):
            conferir(compactos=True)

    @patch("conferir_mapa.requests.get")
    def test_recusa_troca_de_carga_antes_das_paginas(self, get):
        resposta = pagina("oci", 1)
        resposta.json.return_value = dict(carga="a"*64, total=1,
                                          pontos=[dict(lat=-23, lon=-46, registros=1)])
        get.side_effect = [resposta, resposta, pagina("oci", 1), pagina("oci", 1)]
        with self.assertRaisesRegex(ValueError, "inválido"):
            conferir(carga_esperada="")
        get.assert_not_called()
        self.assertFalse(conferir(carga_esperada="b"*64))
        get.assert_called_once()
        self.assertTrue(conferir(carga_esperada="a"*64))
        for chamada in get.call_args_list[-2:]:
            self.assertEqual(chamada.kwargs["params"]["carga"], "a"*64)

class TestOrigemInterna(unittest.TestCase):
    @patch("conferir_mapa.interno")
    def test_interno(self, chamada):
        item = {"lat": -23, "lon": -46, "id": "x"}
        chamada.side_effect = [{"carga":"b"*64,"pontos":[dict(lat=-23,lon=-46,registros=1)]},[item],[item]]
        self.assertTrue(conferir(local=True, compactos=True))
        self.assertEqual(chamada.call_args.args[1]["carga"], "b"*64)
