"""Estima consultas para a versão ativa inteira, incluindo chaves já resolvidas."""
import argparse
from collections import Counter, defaultdict

from enderecos import analisar, simples
from revisar_geo import catalogo, grupo


def resumir(linhas, cidades=None):
    grupos = defaultdict(list)
    motivos = Counter()
    total = 0
    chaves = candidatas = ausentes = 0
    for chave, n in linhas:
        total += n
        chaves += int(chave is not None)
        dados = analisar(chave)
        if not dados.consulta:
            motivos[simples(dados.categoria).replace(" ", "_")] += n
            continue
        candidatas += 1
        endereco = grupo(dados.consulta)
        if cidades is not None and endereco[2:] not in cidades:
            motivos["fora_catalogo"] += n
            ausentes += 1
            continue
        grupos[endereco].append((dados.cep, n))

    conflitos = elegiveis = registros = consultas = 0
    for itens in grupos.values():
        if len({cep for cep, _ in itens if cep}) > 1:
            motivos["ceps_divergentes"] += sum(n for _, n in itens)
            conflitos += 1
            continue
        consultas += 1
        elegiveis += len(itens)
        registros += sum(n for _, n in itens)
    return dict(chaves=chaves, candidatas=candidatas, catalogo=int(cidades is not None),
                fora_catalogo=ausentes, grupos_conflitantes=conflitos,
                elegiveis=elegiveis, participacoes=registros, consultas=consultas,
                repetidas=elegiveis - consultas, total=total,
                **{"revisar_" + k: v for k, v in sorted(motivos.items())})


def consultar(db, cidades=None):
    db.execute("SET TRANSACTION READ ONLY")
    db.execute("SET LOCAL ROLE mapafiis_etl")
    return resumir(db.execute("""
        SELECT p.chave_geo, count(*) FROM public.versao_ativa v
        JOIN public.participacoes p ON p.carga=v.carga
        GROUP BY p.chave_geo
    """), cidades)


if __name__ == "__main__":
    import psycopg

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--municipios", help="CSV de municípios e UFs")
    args = parser.parse_args()
    cidades = None
    if args.municipios:
        with open(args.municipios, encoding="utf-8-sig") as arquivo:
            cidades = catalogo(arquivo)
    with psycopg.connect(host="/var/run/postgresql", dbname="mapafiis", user="ocarun") as db:
        for nome, valor in consultar(db, cidades).items():
            print(f"FII_{nome}={valor}")
