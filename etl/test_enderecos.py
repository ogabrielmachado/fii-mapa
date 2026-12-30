import unittest

import geo
from enderecos import analisar


class Enderecos(unittest.TestCase):
    def test_campos_incompletos(self):
        for marcador in ("S.N.", "SN", "sem nº", "não informado", "N/A", "IGNORADO"):
            with self.subTest(marcador=marcador):
                valor = f"Rua A, 20, {marcador}, São Paulo/SP, CEP 01000-000"
                resultado = analisar(valor)
                self.assertIsNone(resultado.consulta)
                self.assertEqual(resultado.cep, "01000000")
        self.assertIsNotNone(analisar("Rua SN, 20, São Paulo/SP").consulta)

    def test_uf_com_complementos_e_cep(self):
        for endereco, cep in [
            ("Rua A, 229-Santana-CEP: 02037-020-São Paulo-SP-Sala 608", "02037020"),
            ("Rua A, 229, São Paulo - SP - (CEP 02037-020)", "02037020"),
            ("Rua A, 229, São Paulo (SP)", None),
            ("Rua A, 229, São Paulo/SP (1ª andar)", None),
            ("Rua A, 229, São Paulo/SP - unid. 73", None),
        ]:
            with self.subTest(endereco=endereco):
                dados = analisar(endereco)
                self.assertEqual(dados.consulta, ("rua a", "229", "são paulo", "sp"))
                self.assertEqual(dados.cep, cep)

    def test_nao_inferir_uf_ou_aceitar_outro_endereco(self):
        for fim in ("São Paulo", "São Paulo (ZZ)", "São Paulo/SP-Sala 2, Rua B, 20",
                    "São Paulo/SP-Sala 2-RJ", "São Paulo/SP (CEP 02037-020) CEP 01000-000"):
            with self.subTest(fim=fim):
                self.assertIsNone(analisar("Rua A, 229, " + fim).consulta)

    def test_complementos(self):
        for valor in ("Av. Paulista, 1.728, 14º andar, São Paulo/SP",
                      " AV Paulista Nº 1728 – Bela Vista – São Paulo - SP.",
                      "Avenida Paulista, 1728, São Paulo/SP, Brasil, 01310-200"):
            with self.subTest(valor=valor):
                self.assertEqual(geo.separar(valor), ("avenida paulista","1728","são paulo","sp"))

    def test_rua_numerica(self):
        self.assertEqual(geo.separar("R. 7 de Setembro 1231, Cachoeira do Sul - RS"),
                         ("rua 7 de setembro","1231","cachoeira do sul","rs"))
        self.assertEqual(geo.separar("Rua 166, no 325, Nova Lima/MG _torre única _702"),
                         ("rua 166","325","nova lima","mg"))

    def test_nao_inventar_numero_ou_municipio(self):
        for s in ("Rua A, 101", "Rua A, 101, Recife/XX", "Rua A, s/n, Recife/PE",
                  "Rua A, 11/13, Recife/PE", "Rua A, 13 e 15, Recife/PE",
                  "Rua A, 11, 13, Recife/PE", "Rua A, sala 302, Recife/PE",
                  "Rod. BR-381, km 22, Betim/MG", "Estrada X, km 22, Betim/MG",
                  "Fazenda do Sol, 12, Itu/SP", "Rua A, 000, Itu/SP", "", None):
            with self.subTest(s=s):
                self.assertIsNone(geo.separar(s))

    def test_numero_duplicado_da_cvm(self):
        fim = ", sem complemento, Centro, Iturama/MG, Brasil, 38280-971"
        for inicio in ("Rua Frutal, 689, 689", "Rua Frutal 689, 689"):
            dados = analisar(inicio + fim)
            self.assertEqual(dados.consulta, ("rua frutal", "689", "iturama", "mg"))
            self.assertEqual(dados.cep, "38280971")
        for inicio in ("Rua Frutal, 689, 690", "Rua Frutal, 689, 689, 689"):
            self.assertIsNone(geo.separar(inicio + fim))
        self.assertIsNone(geo.separar("Rua Frutal, 689, 689" + fim.split(", Brasil")[0]))

    def test_ponto_antes_do_bairro(self):
        for fim in ("Centro. Rio de Janeiro - RJ", "Centro, Rio de Janeiro/RJ"):
            self.assertEqual(geo.separar("Rua São José, 70. " + fim),
                             ("rua são josé", "70", "rio de janeiro", "rj"))
        for trecho in ("70. 72", "70. Centro, 72", "70. Rua B", "70. Bloco 2"):
            self.assertIsNone(geo.separar("Rua A, " + trecho + ", Recife/PE"))

    def test_cep(self):
        a = analisar("Av. Brasil, 2199, Santa Luzia/MG - CEP. 33.000-000")
        self.assertEqual(a.cep, "33000000")
        r = dict(city="Santa Luzia",street="Av Brasil",state_code="BR-MG",
                 housenumber="2199",postcode="33000-000")
        self.assertTrue(geo.conferir(r,a.consulta,a.cep))
        self.assertFalse(geo.conferir(dict(r,postcode="33100-001"),a.consulta,a.cep))

    def test_consulta_unica_com_cep_e_chaves_preservadas(self):
        fila = [{"n": 1, "k": "Av. Paulista, 100, São Paulo/SP"},
                {"n": 1, "k": "Avenida Paulista, 100, Sao Paulo/SP, 01310-000"}]
        grupos, impacto = geo.planejar(fila, 10, {("sao paulo", "sp")})
        self.assertEqual((len(grupos), impacto), (1, 2))
        self.assertEqual({k for k, _ in grupos[0]}, {r["k"] for r in fila})

    def test_simular_prioriza_soma_sem_reservar(self):
        linhas = [{"k": "Rua A, 10, São Paulo/SP", "n": 5},
                  {"k": "Av. Paulista, 100, São Paulo/SP", "n": 4},
                  {"k": "Avenida Paulista, 100, Sao Paulo/SP", "n": 3}]
        grupos, impacto = geo.planejar(linhas, 1, {("sao paulo", "sp")})
        self.assertEqual((len(grupos), len(grupos[0]), impacto), (1, 2, 7))

    def test_estado_explicito(self):
        for final in ("Estado de São Paulo", "do Estado de Sao Paulo."):
            chave = "Rua Sete de Setembro, 43, município de Sorocaba, " + final
            self.assertEqual(geo.separar(chave), ("rua sete de setembro", "43", "sorocaba", "sp"))
        self.assertEqual(geo.separar("Rua A, 10, Natal - Estado do Rio Grande do Norte"),
                         ("rua a", "10", "natal", "rn"))

    def test_estado_ou_numero_ambiguo(self):
        for chave in ("Rua A, 10, Centro, São Paulo",
                      "Rua A, 10, Natal, Estado de Norte",
                      "Rua A com Rua B, 10, Natal, Estado do Rio Grande do Norte",
                      "Rua A, 10, esquina com Travessa B, Natal/RN",
                      "Estrada da Usina (a 1300 metros), Pontal/SP"):
            with self.subTest(chave=chave):
                self.assertIsNone(geo.separar(chave))

    def test_cep_conflitante_fora_da_fila_impede_reserva(self):
        base = "Rua A, 1, São Paulo/SP"
        linhas = [{"k": base + ", 01000-000", "n": 1},
                  {"k": base + ", 01000-001", "n": 0},
                  {"k": base, "n": 2}]
        for cidades in (None, {("sao paulo", "sp")}):
            self.assertEqual(geo.planejar(linhas, 25, cidades), ([], 0))

    def test_separadores_compactos(self):
        casos = [
            ("Rua Azul, 258 Belo Horizonte MG", ("rua azul", "258", "belo horizonte", "mg")),
            ("Rua Azul,18-Centro -Belo Horizonte -MG", ("rua azul", "18", "belo horizonte", "mg")),
            ("Rua Azul, 706-Jd. Paulista-São Paulo-SP", ("rua azul", "706", "são paulo", "sp")),
            ("Al Azul,50-Bonfim Paulista G4 -Ribeirão Preto/SP - CEP:14029-456",
             ("alameda azul", "50", "ribeirão preto", "sp")),
            ("Na Avenida Azul, nº 4664, Centro, na cidade de Curitiba, PR",
             ("avenida azul", "4664", "curitiba", "pr")),
            ("Praca Azul, 100, São Paulo/SP", ("praça azul", "100", "são paulo", "sp")),
            ("Rua Azul, 229 Condomínio 1801, Edifício K1, CEP 02037-020-Município de São Paulo, Estado de São Paulo.",
             ("rua azul", "229", "são paulo", "sp")),
        ]
        for valor, esperado in casos:
            with self.subTest(valor=valor):
                self.assertEqual(analisar(valor).consulta, esperado)
        self.assertEqual(analisar(casos[-1][0]).cep, "02037020")

    def test_separadores_nao_liberam_ambiguidade(self):
        for valor in ("Rua Azul, 11-13, São Paulo-SP", "Rua Azul, 12-A - Belo Horizonte-MG",
                      "Rua Azul, 12-Centro - Belo Horizonte-XX", "Rua Azul, 12 São Paulo",
                      "Avenida Azul esquina com a Rua Verde,663-Canindé-CE",
                      "Rua Azul, 12-Av. Verde, 20, Belo Horizonte-MG"):
            with self.subTest(valor=valor):
                self.assertIsNone(analisar(valor).consulta)

    def test_grupo_compacto_com_ceps_conflitantes_inclusive_protegido(self):
        filas = [
            {"k": "Rua Azul, 706-Jd. Paulista-São Paulo-SP", "n": 32},
            {"k": "Rua Azul, 706, São Paulo/SP, 04531-010", "n": 1},
            {"k": "R. Azul, 706, São Paulo/SP, 04531-002", "n": 0},
        ]
        cidades = {("sao paulo", "sp")}
        self.assertEqual(geo.planejar(filas, 25, cidades), ([], 0))
        grupos, potencial = geo.planejar(filas[:2], 25, cidades)
        self.assertEqual((len(grupos), potencial), (1, 33))
