from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import Mock
from postgres.agenda_geo import processar


class Agenda(TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.execute.return_value.fetchone.return_value = {"ok": True}
        self.geo = Mock()
        self.geo.m.CotaEsgotada = type("Cota", (Exception,), {})

    def rodar(self, lotes, diario=True, hora=8):
        self.geo.executar.side_effect = lotes
        return processar(self.db, {}, self.geo, diario, lambda: datetime(2026, 12, 30, hora, 30, tzinfo=timezone.utc))

    def test_limite(self):
        self.assertEqual(self.rodar([(100, 15)] * 16), 1500)
        self.assertEqual(self.geo.executar.call_count, 15)

    def test_manual(self):
        self.assertEqual(self.rodar([(100, 10)] * 2, False), 100)

    def test_fila_vazia(self):
        self.assertEqual(self.rodar([(0, 0)]), 0)

    def test_saldo_parcial(self):
        self.assertEqual(self.rodar([(100, 80), (47, 10)]), 147)

    def test_bloqueio(self):
        self.db.execute.return_value.fetchone.return_value = {"ok": False}
        with self.assertRaises(RuntimeError):
            self.rodar([])
        self.geo.executar.assert_not_called()

    def test_virada(self):
        with self.assertRaises(RuntimeError):
            self.rodar([], hora=1)
        self.geo.executar.assert_not_called()

    def test_franquia(self):
        self.geo.m.geocode.side_effect = self.geo.m.CotaEsgotada
        def lote(db, cidades, limite, consultar):
            try:
                consultar()
            except self.geo.m.CotaEsgotada:
                return 100, 0
        with self.assertRaisesRegex(RuntimeError, "Franquia"):
            self.rodar(lote)
        self.geo.executar.assert_called_once()
