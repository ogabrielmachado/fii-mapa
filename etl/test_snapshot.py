import unittest

class Geo(unittest.TestCase):
    def test_validacao_local(self):
        import geo
        partes = geo.separar("av. paulista, nº 37, bela vista, são paulo, sp")
        self.assertEqual(partes, ("avenida paulista","37","são paulo","sp"))
        r = dict(street="Avenida Paulista",city="Sao Paulo",state_code="SP",housenumber="37")
        self.assertTrue(geo.conferir(r,partes))
        for campo in r:
            self.assertFalse(geo.conferir(dict(r,**{campo:"outro"}),partes))
        self.assertIsNone(geo.separar("rua a, s/n, recife, pe"))

class Historico(unittest.TestCase):
    def test_retificacao_sem_imoveis_e_area_ausente(self):
        import main as m
        g = m.pd.DataFrame([["A","2025",1,"F"],["A","2026",1,"F"],["A","2026",2,"F"],
                            ["B","2026",1,"B"]],columns=m.CHAVE+["Nome_Fundo_Classe"])
        i = g.iloc[[0,1,3]][m.CHAVE].assign(Area=["","123","0"])
        _, atuais, serie = m.carteiras([(g,i)])
        self.assertEqual(serie.total.tolist(),[1,0,1])
        self.assertEqual(serie.com_area.tolist(),[0,0,1])
        self.assertTrue(m.pd.isna(serie.area.iloc[0]))
        self.assertEqual(serie.area.iloc[2],0)
        self.assertEqual(atuais[m.CNPJ].tolist(),["B"])
        with self.assertRaisesRegex(ValueError,"sem informe"):
            m.carteiras([(g.iloc[1:],i)])
