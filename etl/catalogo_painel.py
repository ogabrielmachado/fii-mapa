"""Gera catálogo para a revisão administrativa, sem dados dos imóveis."""
import csv
import json
import sys

from enderecos import ESTADOS, simples
from revisar_geo import catalogo, UF
from revisar_uf import indice


def gerar(arquivo):
    estados = indice(catalogo(arquivo))
    arquivo.seek(0)
    resultado = {}
    for linha in csv.DictReader(arquivo):
        nome = linha["nome"]
        chave = simples(nome)
        uf = UF[linha["codigo_uf"]]
        unico = len(estados[chave]) == 1 and ESTADOS.get(chave, uf) == uf
        # Manter homônimos para detectar conflitos nas partes anteriores.
        resultado[chave] = f"{nome} · {uf.upper()}" if unico else None
    return resultado


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig") as fonte:
        print(json.dumps(gerar(fonte), sort_keys=True, ensure_ascii=False, indent=2))
