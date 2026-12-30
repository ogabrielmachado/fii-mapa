"""Simula duas publicações e uma preparação sem confirmação em pasta temporária."""
from pathlib import Path
from shutil import copyfile
from subprocess import run
from tempfile import TemporaryDirectory

with TemporaryDirectory() as pasta:
    base = Path(pasta)
    worker = base / "worker"
    worker.mkdir()
    script = worker / "ativos-staging.mjs"
    copyfile("worker/ativos-staging.mjs", script)
    ativos = base / "frontend/dist-staging/assets"
    ativos.mkdir(parents=True)

    def preparar(versao):
        for arquivo in ativos.iterdir():
            arquivo.unlink()
        (ativos / f"index-{versao}.js").write_text(versao)
        run(["node", script, "preparar"], check=True)
        return {p.name for p in ativos.iterdir()}

    (ativos / "index-original.js").write_text("original")
    (ativos / "revisao-v1.js").write_text("admin")
    (ativos / "outro.txt").write_text("fora")
    run(["node", script, "preparar"], check=True)
    run(["node", script, "confirmar"], check=True)
    assert preparar("simulado")=={"index-original.js","index-simulado.js"}
    assert preparar("segundaa")=={"index-original.js","index-segundaa.js"}
    run(["node", script, "confirmar"], check=True)
    assert preparar("terceira")=={"index-segundaa.js","index-terceira.js"}
    print("Retenção de uma versão OK")
