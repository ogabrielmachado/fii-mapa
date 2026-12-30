"""Gera o índice do painel em stdout, sem publicar chaves de endereço."""
import csv
import hashlib
import json
import sys

from revisar_geo import catalogo, simples, UF
from revisar_uf import indice, sugerir


def exportar(municipios, chaves):
    estados = indice(catalogo(municipios))
    municipios.seek(0)
    nomes = {(simples(r["nome"]), UF[r["codigo_uf"]]): r["nome"]
             for r in csv.DictReader(municipios)}
    resultado = {}
    for chave in chaves:
        local = sugerir(chave, estados)
        if local:
            identificador = hashlib.sha256(chave.encode()).hexdigest()
            resultado[identificador] = f"{nomes[local]} · {local[1].upper()}"
    if not resultado:
        raise ValueError("Sem sugestões para exportar")
    return resultado


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig") as arquivo:
        print(json.dumps(exportar(arquivo, json.load(sys.stdin)), ensure_ascii=False,
                         sort_keys=True, indent=2))
