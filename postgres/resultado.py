"""ExecStopPost registra a conclusão, inclusive após falha do processo."""
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    nome, = sys.argv[1:]
    if nome not in ("geo", "backup"):
        raise SystemExit(2)
    arquivo = Path("/var/lib/mapafiis-horarios") / nome
    arquivo.write_text("ok" if os.environ.get("SERVICE_RESULT") == "success" else "erro")
