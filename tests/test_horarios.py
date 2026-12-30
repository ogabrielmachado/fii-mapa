from unittest import TestCase
from unittest.mock import patch, Mock, mock_open
from subprocess import TimeoutExpired

from postgres.leitura import horarios


class Horarios(TestCase):
    def test_conclusoes_e_timer(self):
        with patch("pathlib.Path.stat", side_effect=[Mock(st_mtime=100), Mock(st_mtime=200)]), \
             patch("pathlib.Path.open", mock_open(read_data=b"ok")), \
             patch("subprocess.check_output", return_value="ActiveState=active\nNextElapseUSecRealtime=Wed 2026-12-30 07:05:00 UTC\n"):
            self.assertEqual(horarios(), {"geo": 100, "backup": 200, "geoEstado": "ok", "backupEstado": "ok",
                                          "proximoBackup": 1798614300, "proximoGeo": 1798614300})

    def test_ausencia_de_dados(self):
        with patch("pathlib.Path.stat", side_effect=FileNotFoundError), \
             patch("subprocess.check_output", side_effect=TimeoutExpired("systemctl", 1)):
            self.assertEqual(horarios(), {})

    def test_timer_parado(self):
        with patch("pathlib.Path.stat", return_value=Mock(st_mtime=0)), \
             patch("subprocess.check_output", return_value="ActiveState=inactive\nNextElapseUSecRealtime=Wed 2026-12-30 07:05:00 UTC\n"):
            self.assertEqual(horarios(), {})
