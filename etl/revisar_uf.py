"""Sugestões para revisão humana. Não altera endereços nem chama APIs."""
from collections import Counter, defaultdict
import re

from enderecos import CEP, ESTADOS, analisar, simples
from revisar_geo import catalogo


def indice(cidades):
    estados = defaultdict(set)
    for cidade, uf in cidades:
        estados[cidade].add(uf)
    return estados


def sugerir(chave, estados):
    """Exige município no final, UF única no catálogo e via com número."""
    if analisar(chave).categoria != "UF ausente ou inválida":
        return None
    texto = CEP.sub("", chave.casefold()).strip(" ,.-")
    municipio = re.split(r"\s*,\s*|\s+-\s+", simples(texto))[-1]
    ufs = estados.get(municipio, set())
    if len(ufs) != 1:
        return None
    uf = next(iter(ufs))
    # Espírito Santo também é município do RN. O nome isolado pode ser a UF.
    if municipio in ESTADOS and ESTADOS[municipio] != uf:
        return None
    dados = analisar(texto + "/" + uf)
    if dados.consulta and simples(dados.consulta[2]) == municipio:
        return municipio, uf
    return None


def resumir(linhas, cidades):
    estados = indice(cidades)
    contagem = Counter()
    ceps = set()
    for chave, n in linhas:
        dados = analisar(chave)
        if dados.categoria != "UF ausente ou inválida":
            continue
        contagem["sem_uf"] += n
        if dados.cep:
            ceps.add(dados.cep)
            contagem["com_cep"] += n
        if sugerir(chave, estados):
            contagem["sugestoes"] += n
            contagem["chaves_sugeridas"] += 1
            if dados.cep:
                contagem["sugestoes_com_cep"] += n
    contagem["ceps_distintos"] = len(ceps)
    return contagem


if __name__ == "__main__":
    import psycopg

    with open("municipios.csv", encoding="utf-8-sig") as arquivo:
        cidades = catalogo(arquivo)
    with psycopg.connect(host="/var/run/postgresql", dbname="mapafiis", user="ocarun") as db:
        db.execute("SET TRANSACTION READ ONLY")
        db.execute("SET LOCAL ROLE mapafiis_etl")
        linhas = db.execute("""
            SELECT p.chave_geo, count(*) FROM public.versao_ativa v
            JOIN public.participacoes p ON p.carga=v.carga
            GROUP BY p.chave_geo
        """)
        for nome, valor in resumir(linhas, cidades).items():
            print(f"FII_{nome}={valor}")
