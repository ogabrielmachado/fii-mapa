import os
import unittest
from pathlib import Path
from unittest.mock import patch

import snapshot_pg


@unittest.skipUnless(os.getenv("MAPAFIIS_TEST_SOCKET"), "Requer PostgreSQL local de teste")
class CargaPostgres(unittest.TestCase):
    def test_publicacao_atomica(self):
        import psycopg

        host = os.environ["MAPAFIIS_TEST_SOCKET"]
        self.assertTrue(Path(host).is_absolute())
        ddl = (Path(__file__).resolve().parents[1] / "postgres/schema.sql").read_text()
        with psycopg.connect(host=host, dbname="postgres") as db:
            db.execute("CREATE SCHEMA teste_carga")
            db.execute("SET LOCAL search_path = teste_carga")
            # Exercita apenas o esquema relacional. PostGIS tem teste SQL próprio.
            db.execute(ddl[ddl.index("CREATE TABLE cargas"):ddl.index("CREATE TABLE geocodificacoes")])
            db.execute(ddl[ddl.index("CREATE TABLE lotes_v2"):ddl.index("CREATE TABLE revisoes_geo")])
            linhas = {
                "informes": [["A", "2026", 1, "F", "", None, "Não", "", ""]],
                "participacoes": [["id", "A", "Nome", "Rua", "rua", "Tipo", None, "", "linha"]],
                "historico_v2": [["A", "2026", 1, 1, None, 0]],
            }
            stats = {"fundos": 1, "registros": 1, "historico": 1}
            with patch.object(snapshot_pg.snapshot, "preparar", return_value=(stats, linhas)):
                def publicar(raw):
                    return snapshot_pg.publicar({"2026": raw}, db)

                self.assertEqual(publicar(b"a"), stats)
                self.assertEqual(publicar(b"a"), "Sem alterações")
                linhas["historico_v2"][0][3] = 2
                with self.assertRaisesRegex(ValueError, "diverge"):
                    publicar(b"b")
                self.assertEqual(db.execute("SELECT count(*) FROM cargas").fetchone(), (1,))
                linhas["historico_v2"][0][3] = 1
                self.assertEqual(publicar(b"b"), stats)
                self.assertEqual(db.execute(
                    "SELECT count(*) FROM cargas WHERE publicado IS NOT NULL"
                ).fetchone(), (2,))
            db.rollback()


class Historico(unittest.TestCase):
    def test_janela_incompleta(self):
        with self.assertRaisesRegex(ValueError, "incompleta"):
            snapshot_pg.preparar({"2022": b"", "2025": b"", "2026": b""})

    def test_historico_preserva_carteira_recente(self):
        import pandas as pd

        hist = pd.DataFrame([["A", "2019", 1, 0, None, 0], ["B", "2019", 1, 2, 10, 2]],
                            columns=["cnpj", "data", "v", "total", "area", "com_area"])
        tabelas = {"informes": [["A"]], "historico_v2": [["A", "2021"]]}
        stats = {"historico": 1, "periodos_sem_imoveis": 0}
        with patch.object(snapshot_pg.snapshot, "preparar", return_value=(stats, tabelas)) as recentes, \
             patch.object(snapshot_pg.snapshot.m, "carteiras",
                          return_value=(None, None, hist.set_index(["cnpj", "data"]))):
            resumo, dados = snapshot_pg.preparar({"2019": b"a", "2020": b"b", "2021": b"c"})
        recentes.assert_called_once_with({"2020": b"b", "2021": b"c"})
        self.assertEqual(resumo["historico"], 2)
        self.assertEqual(resumo["referencias_fora_da_carteira"], 1)
        self.assertEqual(dados["historico_v2"][-1], ["A", "2019", 1, 0, None, 0])

    def test_bloqueia_perda_historica_mesmo_com_carteira_estavel(self):
        from unittest.mock import MagicMock

        db = MagicMock()
        cur = db.cursor.return_value.__enter__.return_value
        cur.fetchone.side_effect = [None, ('{"fundos":10,"registros":20,"historico":100}', '{}')]
        stats = {"fundos":10, "registros":20, "historico":89}
        with patch.object(snapshot_pg, "preparar", return_value=(stats, {})):
            with self.assertRaisesRegex(ValueError, "Queda superior"):
                snapshot_pg.publicar({"2026": b"novo"}, db)
        cur.copy.assert_not_called()
