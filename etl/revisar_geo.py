"""Triagem local das chaves da CVM, sem persistência ou geocodificação."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from enderecos import analisar, simples

UF = dict(zip("11 12 13 14 15 16 17 21 22 23 24 25 26 27 28 29 31 32 33 35 41 42 43 50 51 52 53".split(),
              "ro ac am rr pa ap to ma pi ce rn pb pe al se ba mg es rj sp pr sc rs ms mt go df".split()))


def catalogo(arquivo):
    cidades = set()
    for linha in csv.DictReader(arquivo):
        nome = simples(linha["nome"])
        codigo = linha["codigo_uf"]
        if not nome or codigo not in UF or not linha["codigo_ibge"].startswith(codigo):
            raise ValueError("Município ou UF inválidos no catálogo")
        cidades.add((nome, UF[codigo]))
    if not cidades:
        raise ValueError("Catálogo vazio")
    return cidades


def grupo(consulta):
    rua, numero, cidade, uf = consulta
    return simples(rua), numero, simples(cidade), uf


def filtrar(candidatas, cidades):
    """Conserva a ordem da fila e retém o grupo inteiro quando os CEPs divergem."""
    validas = []
    ceps = defaultdict(set)
    for chave, dados in candidatas:
        conciliar = grupo(dados.consulta)
        if cidades is not None and conciliar[2:] not in cidades:
            continue
        if dados.cep:
            ceps[conciliar].add(dados.cep)
        validas.append((chave, dados))
    return [(chave, dados) for chave, dados in validas
            if len(ceps[grupo(dados.consulta)]) <= 1]


def revisar(chaves, cidades):
    distintas = sorted(set(filter(None, chaves)))
    grupos = defaultdict(list)
    ausentes = Counter()
    for chave in distintas:
        dados = analisar(chave)
        if not dados.consulta:
            continue
        consulta = grupo(dados.consulta)
        local = consulta[2:]
        if local not in cidades:
            ausentes[local] += 1
        else:
            grupos[consulta].append(dados.cep)
    conflitos = sum(len(set(filter(None, ceps))) > 1 for ceps in grupos.values())
    encontradas = sum(map(len, grupos.values()))
    return {
        "chaves": len(distintas),
        "candidatas": encontradas + sum(ausentes.values()),
        "municipio_uf_encontrados": encontradas,
        "apos_triagem": sum(len(v) for v in grupos.values() if len(set(filter(None, v))) <= 1),
        "revisar_municipio": sum(ausentes.values()),
        "grupos_via_numero_municipio_uf": len(grupos),
        "grupos_com_ceps_divergentes": conflitos,
        "conflitos": [list(grupo) + [sorted(set(filter(None, ceps)))]
                      for grupo, ceps in grupos.items() if len(set(filter(None, ceps))) > 1],
        "municipios_para_revisao": [
            [nome, uf, n] for (nome, uf), n in ausentes.most_common()
        ],
    }


if __name__ == "__main__":
    import snapshot

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("municipios", type=Path)
    parser.add_argument("zips", type=Path, nargs="+", help="Arquivos locais AAAA.zip")
    args = parser.parse_args()
    with args.municipios.open(encoding="utf-8-sig") as arquivo:
        cidades = catalogo(arquivo)
    fontes = {p.stem: p.read_bytes() for p in args.zips}
    if len(fontes) != len(args.zips):
        parser.error("Ano duplicado")
    _, tabelas = snapshot.preparar(fontes)
    print(json.dumps(revisar((r[4] for r in tabelas["participacoes"]), cidades),
                     ensure_ascii=False, indent=2))
