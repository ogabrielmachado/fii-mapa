import unittest
from unittest.mock import Mock

from triagem_pg import consultar, resumir


class Triagem(unittest.TestCase):
    def test_versao_ativa_somente_leitura(self):
        db = Mock()
        db.execute.side_effect = [None, None, [
            ("Av. Paulista, 100, São Paulo/SP", 3),
            ("Avenida Paulista, 100, Sao Paulo/SP, 01310-000", 2),
            ("Rua A, 1, Recife/PE", 4), ("sem endereço", 1)]]
        resultado = consultar(db, {("sao paulo", "sp")})
        self.assertEqual([c.args[0] for c in db.execute.call_args_list[:2]],
                         ["SET TRANSACTION READ ONLY", "SET LOCAL ROLE mapafiis_etl"])
        self.assertEqual(resultado, dict(chaves=4, candidatas=3, catalogo=1,
                         fora_catalogo=1, grupos_conflitantes=0, elegiveis=2,
                         participacoes=5, consultas=1, repetidas=1, total=10,
                         revisar_fora_catalogo=4, revisar_uf_ausente_ou_invalida=1))

    def test_conflito_exclui_inclusive_chave_sem_cep(self):
        base = "Av. Paulista, 100, São Paulo/SP"
        r = resumir([(base + fim, 1) for fim in ("", ", 01310-000", ", 01310-001")])
        self.assertEqual(r["grupos_conflitantes"], 1)
        self.assertEqual(r["consultas"], 0)
        self.assertEqual(r["elegiveis"], 0)
        self.assertEqual(r["revisar_ceps_divergentes"], 3)

    def test_participacoes_sem_chave_e_enderecos_repetidos(self):
        r = resumir([(None, 7), ("Rodovia BR 101 km 10", 5),
                     ("Rua A, 15, Recife/PE", 4), ("Rua A, s/n, Recife/PE", 2)])
        self.assertEqual(r["chaves"], 3)
        self.assertEqual(r["revisar_invalido"], 7)
        self.assertEqual(r["revisar_rodovia_ou_km"], 5)
        self.assertEqual(r["revisar_sem_numero"], 2)
        self.assertEqual(r["total"], 18)
        revisar = sum(n for k, n in r.items() if k.startswith("revisar_"))
        self.assertEqual(revisar + r["participacoes"], r["total"])
