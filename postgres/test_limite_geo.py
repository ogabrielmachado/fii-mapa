"""Simula o cliente do lote sem contato com serviços externos. PYTHONPATH=etl."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import geo_pg


class Limite(TestCase):
    def test_fim_do_dia(self):
        item = SimpleNamespace(cep=None, consulta=("rua a", "1", "curitiba", "pr"))
        fila = [[(str(i), item)] for i in range(101)]
        for saldo in (0, 1, 25, 99, 100, 101):
            db = Mock(autocommit=True)
            db.execute.return_value.fetchall.return_value = [{"carga": "v"}]
            db.execute.return_value.fetchone.side_effect = (
                [{"ok": True}] + [{"carga": "v"}, {"ok": True}] * saldo
                + [{"carga": "v"}, {"ok": False}])
            db.transaction.return_value = nullcontext()
            provedor = Mock(return_value=(None, None))
            with patch.object(geo_pg, "planejar", return_value=(fila, 101)):
                self.assertEqual(geo_pg.executar(db, {}, 100, provedor), (min(saldo, 100), 0))
            self.assertEqual(provedor.call_count, min(saldo, 100))
            db.execute.assert_called_with("SELECT pg_advisory_unlock(217834)")

    def test_lote_maior_recusado(self):
        db = Mock(autocommit=True)
        with self.assertRaises(ValueError):
            geo_pg.executar(db, {}, 101)
        db.execute.assert_not_called()
