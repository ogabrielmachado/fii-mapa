from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class Rodada(unittest.TestCase):
    def simular(self, base=100, saldo=1400, passo=100, resultado="success", dia="2026-12-29", hora="1200"):
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp)
            script = Path(__file__).with_name("rodada_geo.sh").read_text()
            (local/"rodada.sh").write_text(script.replace("/var/lib/mapafiis-geo", tmp))
            for nome, corpo in {
                "date": 'case "$2" in +%F) echo 2026-12-29;; *) echo "$HORA";; esac',
                "systemctl": """case "$4" in
                    ActiveState) echo inactive;;
                    ExecMainStartTimestampMonotonic) echo 5;;
                    ExecMainStatus) echo 0;;
                    Result) echo "$RESULTADO";;
                esac""",
                "lote_geo.sh": 'echo "$BASE_GEO $2" >> chamadas; echo FII_lote=iniciado',
                "conferir_rotinas.sh": 'echo FII_reservas=$((BASE_GEO+PASSO)); echo FII_pontos_ok 542 154'
            }.items():
                (local/nome).write_text("#!/bin/sh\n"+corpo)
                (local/nome).chmod(0o700)
            r = subprocess.run(["bash","rodada.sh",dia,str(base),str(saldo)],cwd=tmp,
                env=dict(PATH=tmp+":"+os.defpath, PASSO=str(passo), RESULTADO=resultado,HORA=hora),
                timeout=8,capture_output=True)
            chamadas = local/"chamadas"
            return r.returncode, chamadas.read_text().splitlines() if chamadas.exists() else []

    def test_limites(self):
        self.assertEqual(self.simular(), (0,[f"{n} {1500-n}" for n in range(100,1500,100)]))
        self.assertEqual(self.simular(saldo=199), (0,["100 199"]))
        for op in (dict(hora="2325"),dict(base=1450),dict(saldo=99)):
            self.assertEqual(self.simular(**op),(0,[]))
        self.assertEqual(self.simular(dia="2026-12-28"),(2,[]))

    def test_parada(self):
        for passo in (0, 39, 99):
            self.assertEqual(self.simular(passo=passo),(0,["100 1400"]))
        self.assertEqual(self.simular(passo=101),(1,["100 1400"]))
        self.assertEqual(self.simular(resultado="failed"),(1,["100 1400"]))
