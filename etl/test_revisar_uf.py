import unittest

from revisar_uf import indice, resumir, sugerir


class RevisarUF(unittest.TestCase):
    cidades = {("sao paulo", "sp"), ("espirito santo", "rn"),
               ("bom jesus", "pi"), ("bom jesus", "rs")}

    def test_sugestao_sem_modificar_original(self):
        chave = "Rua A, 32 - São Paulo - CEP 01000-001"
        self.assertEqual(sugerir(chave, indice(self.cidades)), ("sao paulo", "sp"))
        self.assertEqual(resumir([(chave, 3), ("Rua B, 12, São Paulo", 1),
                                  ("Rua C, 22, São Paulo/SP", 2)], self.cidades),
                         dict(sem_uf=4, com_cep=3, ceps_distintos=1, sugestoes=4,
                              chaves_sugeridas=2, sugestoes_com_cep=3))

    def test_rejeita_ambiguidade(self):
        for chave in ("Rua A, 32, Bom Jesus", "Rua A, 32, Cariacica, Espírito Santo",
                      "Rua A, 32, São Paulo/SP", "Rua A, 32, Bairro São Paulo",
                      "Rua A, São Paulo", "Rua A, 32, São Paulo/ZZ", None):
            with self.subTest(chave=chave):
                self.assertIsNone(sugerir(chave, indice(self.cidades)))
