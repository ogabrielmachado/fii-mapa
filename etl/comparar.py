"""Relatório local da carteira recente e das linhas de movimentação da CVM."""
import csv
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import main as m
import snapshot


def eventos(ano, raw, revisoes):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for tipo in ("aquisicao", "alienacao"):
            nome = f"inf_trimestral_fii_{tipo}_imovel_{ano}.csv"
            with z.open(nome) as arquivo:
                leitor = csv.DictReader(io.TextIOWrapper(arquivo, encoding="latin1"),
                                        delimiter=";", quoting=csv.QUOTE_NONE)
                for linha in leitor:
                    if None in linha or None in linha.values():
                        raise ValueError(f"{nome} linha {leitor.line_num} inconsistente")
                    cnpj = linha.get(m.CNPJ, linha.get("CNPJ_Fundo", "")).strip()
                    data = linha[m.DATA].strip()
                    versao = int(linha[m.VERSAO])
                    if revisoes[cnpj, data] == versao:
                        yield dict(cnpj=cnpj, referencia=data, versao=versao, tipo=tipo,
                                   imovel=linha["Nome_Imovel"], arquivo=nome, linha=leitor.line_num)


def comparar(tabelas):
    fundos = {c: dict(nome=nome, referencia=data, segmento=segmento or "Sem segmento",
                      ticker_candidato=ticker, registros=0, enderecos_em_comum=0)
              for c, data, _, nome, _, ticker, _, segmento, _ in tabelas["informes"]}
    enderecos = defaultdict(set)
    for _, cnpj, _, _, chave, *_ in tabelas["participacoes"]:
        fundos[cnpj]["registros"] += 1
        if chave:
            enderecos[chave].add(cnpj)
    comuns = {k: sorted(v) for k, v in enderecos.items() if len(v) > 1}
    for grupo in comuns.values():
        for cnpj in grupo:
            fundos[cnpj]["enderecos_em_comum"] += 1
    return fundos, comuns


def relatorio(fontes):
    anos = sorted(fontes)
    if len(anos) < 2:
        raise ValueError("Forneça ao menos dois anos")
    _, tabelas = snapshot.preparar({a: fontes[a] for a in anos[-2:]})
    fundos, comuns = comparar(tabelas)
    movimentos = []
    for ano in anos:
        gerais, _ = m.ler_zip(fontes[ano], ano)
        revisoes = gerais.groupby([m.CNPJ, m.DATA])[m.VERSAO].max().to_dict()
        movimentos.extend(eventos(ano, fontes[ano], revisoes))
    totais = Counter((r["cnpj"], r["tipo"]) for r in movimentos)
    for cnpj, fundo in fundos.items():
        for tipo in ("aquisicao", "alienacao"):
            fundo[tipo] = totais[cnpj, tipo]
    return dict(anos=anos, janela_carteira=anos[-2:], fundos=fundos,
                segmentos=Counter(f["segmento"] for f in fundos.values()),
                enderecos_em_comum=comuns, linhas_de_movimentacao=movimentos,
                aviso="Endereço comum não comprova copropriedade. Tickers candidatos. "
                      "Contagens de linhas declaradas, inclusive de fundos fora da janela recente.")


if __name__ == "__main__":
    arquivos = [Path(p) for p in sys.argv[1:]]
    fontes = {p.stem[-4:]: p.read_bytes() for p in arquivos}
    if len(fontes) != len(arquivos):
        raise ValueError("Ano duplicado")
    print(json.dumps(relatorio(fontes), ensure_ascii=False))
