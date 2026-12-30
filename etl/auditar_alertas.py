"""Aplica as regras do painel à carteira CVM, sem consultar a fila nem geocodificar."""
from collections import Counter
import json
from pathlib import Path
import subprocess

import main
import snapshot


def auditar(fontes):
    _, atuais, _ = main.carteiras(main.ler_zip(raw, ano) for ano, raw in fontes.items())
    chaves = Counter(main.chave_geo(valor) for valor in atuais.Endereco)
    for ausente in main.SEM_ENDERECO:
        chaves.pop(ausente, None)
    # Node 24 executa o mesmo TypeScript usado no Worker. Só contagens saem em stdout.
    script = """
import {alertasEndereco} from './alertas-endereco.ts'
import {readFileSync} from 'node:fs'
const motivos={}
let com_alertas=0, registros_com_alertas=0
for(const [chave,n] of JSON.parse(readFileSync(0,'utf8'))){
  const alertas=alertasEndereco(chave)
  if(!alertas.length)continue
  com_alertas++
  registros_com_alertas+=n
  for(const motivo of alertas) motivos[motivo]=(motivos[motivo]??0)+1
}
console.log(JSON.stringify({com_alertas,registros_com_alertas,motivos}))
"""
    saida = subprocess.run(
        ["node", "--input-type=module", "-e", script], check=True, capture_output=True,
        cwd=Path(__file__).resolve().parents[1] / "worker/src",
        input=json.dumps(list(chaves.items())).encode(),
    )
    return dict(anos=list(fontes), registros=len(atuais), chaves=len(chaves),
                sem_chave=len(atuais)-sum(chaves.values()), **json.loads(saida.stdout))


if __name__ == "__main__":
    print(json.dumps(auditar(dict(snapshot.arquivos())), ensure_ascii=False, indent=2))
