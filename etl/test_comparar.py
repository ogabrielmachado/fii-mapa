import io
import unittest
import zipfile
from comparar import comparar, eventos


class Comparacao(unittest.TestCase):
    def test_chaves_distintas(self):
        fundos, comuns = comparar({
            "informes": [[c, "2026", 1, c, "", None, "", "", ""] for c in "AB"],
            "participacoes": [[1, c, "", "", k] for c, k in
                              [("A", "x"), ("A", "x"), ("B", "x"), ("A", None)]]})
        self.assertEqual(comuns, {"x": ["A", "B"]})
        self.assertEqual(fundos["A"]["registros"], 3)
        self.assertEqual(fundos["A"]["enderecos_em_comum"], 1)

    def test_revisao(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for tipo in ("aquisicao", "alienacao"):
                z.writestr(f"inf_trimestral_fii_{tipo}_imovel_2019.csv",
                           "CNPJ_Fundo;Data_Referencia;Versao;Nome_Imovel\nA;D;1;X\nA;D;2;Y\n")
        linhas = list(eventos("2019", buf.getvalue(), {("A", "D"): 2}))
        self.assertEqual([i["imovel"] for i in linhas], ["Y", "Y"])
