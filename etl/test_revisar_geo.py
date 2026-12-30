import io
import unittest

from revisar_geo import catalogo, revisar


class Revisao(unittest.TestCase):
    def test_municipio_e_uf(self):
        cidades = catalogo(io.StringIO("codigo_ibge,codigo_uf,nome\n3550308,35,São Paulo\n"))
        chave = "Rua A, 123, Sao Paulo/SP"
        r = revisar([chave, chave, None, "Rua B, 12, Bela Vista/SP",
                     "Rua B, 12, São Paulo/RJ", "sem endereço"], cidades)
        self.assertEqual(r["chaves"], 4)
        self.assertEqual(r["candidatas"], 3)
        self.assertEqual(r["municipio_uf_encontrados"], 1)
        self.assertEqual(r["revisar_municipio"], 2)

    def test_conflito_de_cep(self):
        chave = "Av. Paulista, 100, São Paulo/SP"
        r = revisar([chave, chave + ", 01310-000", chave + ", 01310-001"],
                    {("sao paulo", "sp")})
        self.assertEqual(r["grupos_via_numero_municipio_uf"], 1)
        self.assertEqual(r["grupos_com_ceps_divergentes"], 1)

    def test_catalogo_inconsistente(self):
        with self.assertRaises(ValueError):
            catalogo(io.StringIO("codigo_ibge,codigo_uf,nome\n3550308,33,São Paulo\n"))

    def test_fila_sem_consumo_para_conflitos(self):
        from enderecos import analisar
        from revisar_geo import filtrar
        chaves = ["Rua A, 1, São Paulo/SP", "Rua A, 1, Sao Paulo/SP, 01000-000",
                  "Rua A, 1, São Paulo/SP, 01000-001", "Rua B, 2, Bela Vista/SP",
                  "Rua C, 3, da cidade de São Paulo/SP"]
        fila = [(s, analisar(s)) for s in chaves]
        self.assertEqual(filtrar(fila, {("sao paulo", "sp")}), [fila[-1]])
