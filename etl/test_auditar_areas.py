import unittest
from auditar_areas import medir


class Areas(unittest.TestCase):
    def test_precisao_e_ausencias(self):
        r = medir(["10000000", "2,25", "1.5", "0.01", "", "0"])
        self.assertEqual(r["restante"], "0.01")
        self.assertEqual(r["tres_maiores"], "10000003.75")
        self.assertEqual(r["ausentes"], 1)
        self.assertEqual(r["zeros"], 1)
        self.assertEqual(r["acima_ou_igual_10_milhoes"], 1)

    def test_sem_denominador(self):
        for areas in ([""], ["0"], ["1", "-1"]):
            self.assertIsNone(medir(areas)["percentual"])

    def test_nao_finito(self):
        with self.assertRaises(ValueError):
            medir(["NaN"])
