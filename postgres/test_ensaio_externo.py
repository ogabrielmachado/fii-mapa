import base64
import datetime
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from postgres.ensaio_externo import baixar, BUCKET, comparar, conferir_reservas


class BackupExterno(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / "teste.dump"
        self.dia = datetime.date(2026, 12, 27)
        self.cliente = Mock()
        self.cliente.get_namespace.return_value.data = "ns"
        self.resposta = self.cliente.get_object.return_value
        self.dados = b"PGDMPteste"
        self.resposta.data.raw.read.return_value = self.dados
        self.resposta.headers = {
            "last-modified": "Sun, 27 Dec 2026 07:05:00 GMT",
            "content-length": str(len(self.dados)),
            "content-md5": base64.b64encode(hashlib.md5(self.dados).digest()).decode(),
        }

    def test_rotacao(self):
        baixar(self.cliente, self.dia, self.arquivo)
        self.cliente.get_object.assert_called_once_with("ns", BUCKET, "diario-0.dump")
        self.assertEqual(self.arquivo.read_bytes(), self.dados)

    def test_recusa_corrupcao(self):
        for dados in (b"PGDMP", b"PGDMPoutro", b"html erro!"):
            with self.subTest(dados=dados), self.assertRaises(ValueError):
                self.resposta.data.raw.read.return_value = dados
                baixar(self.cliente, self.dia, self.arquivo)
            self.assertFalse(self.arquivo.exists())

    def test_limite_antes_da_leitura(self):
        self.resposta.headers["content-length"] = "100000001"
        with self.assertRaises(ValueError):
            baixar(self.cliente, self.dia, self.arquivo)
        self.resposta.data.raw.read.assert_not_called()

    def test_semana_anterior(self):
        self.resposta.headers["last-modified"] = "Sun, 20 Dec 2026 07:05:00 GMT"
        with self.assertRaises(ValueError):
            baixar(self.cliente, self.dia, self.arquivo)
        self.resposta.data.raw.read.assert_not_called()
        self.assertFalse(self.arquivo.exists())

    def test_comparar_api(self):
        resumo = {"fundos": 1, "registros": 5, "historico": 8}
        mapa = {"carga": "a", "pontos": [{"registros": 2}, {"registros": 1}]}
        totais = [1, 5, 8, 3, 2]
        with patch("postgres.ensaio_externo.consultar") as api:
            api.side_effect = [resumo, mapa] * 7
            comparar("a", totais)
            with self.assertRaises(ValueError):
                comparar("b", totais)
            for indice in range(5):
                alterados = totais.copy()
                alterados[indice] += 1
                with self.subTest(indice=indice), self.assertRaises(ValueError):
                    comparar("a", alterados)

    def test_mesmos_totais_com_local_alterado(self):
        resumo = {"fundos": 1, "registros": 5, "historico": 8}
        mapa = {"carga": "a", "pontos": [{"lat": -20, "lon": -45, "registros": 2}]}
        with patch("postgres.ensaio_externo.consultar") as api:
            api.side_effect = [resumo, mapa] * 2
            comparar("a", [1, 5, 8, 2, 1], {(-20, -45): 2})
            with self.assertRaises(ValueError):
                comparar("a", [1, 5, 8, 2, 1], {(-21, -45): 2})


class ReservasBackup(unittest.TestCase):
    hoje = datetime.date(2026, 12, 30)
    ontem = datetime.date(2026, 12, 29)

    def conferir(self, atual, copia, anterior, referencia=None):
        sql = Mock(side_effect=[str(copia), str(anterior)])
        with patch("postgres.ensaio_externo.consultar", return_value={"reservas": atual}):
            conferir_reservas(sql, self.hoje, referencia)
        return sql

    def test_lote_antes_da_meia_noite(self):
        sql = self.conferir(0, 0, 1043, (self.ontem, 1043))
        self.assertIn("2026-12-30", sql.call_args_list[0].args[0])
        self.assertIn("2026-12-29", sql.call_args_list[1].args[0])

    def test_copia_anterior_ao_lote(self):
        for total in (0, 1021, 1044):
            with self.subTest(total=total), self.assertRaises(ValueError):
                self.conferir(0, 0, total, (self.ontem, 1043))

    def test_dia_corrente(self):
        self.assertEqual(self.conferir(1500, 1500, None).call_count, 1)
        for atual, copia in [(23, 0), (0, 23), (1501, 1501), (False, 0), ("0", 0)]:
            with self.subTest(atual=atual), self.assertRaises(ValueError):
                self.conferir(atual, copia, None)
