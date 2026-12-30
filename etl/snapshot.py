"""Carga aditiva de homologação. A publicação troca apenas o ponteiro ativo."""
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter, defaultdict

import main as m
from audit import resumo


def arquivos(desde=None):
    catalogo = m.HTTP.get(m.CVM + "/", timeout=30)
    catalogo.raise_for_status()
    anos = sorted(set(re.findall(r'href="inf_trimestral_fii_(\d{4})\.zip"', catalogo.text)))
    if len(anos) < 2:
        raise ValueError("Catálogo incompleto")
    selecionados = anos[-2:]
    if desde is not None:
        selecionados = [str(i) for i in range(desde, int(anos[-1]) + 1)]
        if len(selecionados) < 2 or not set(selecionados).issubset(anos):
            raise ValueError("Janela histórica incompleta")
    for ano in selecionados:
        resposta = m.HTTP.get(f"{m.CVM}/inf_trimestral_fii_{ano}.zip", timeout=120)
        resposta.raise_for_status()
        yield ano, resposta.content


def codigos(fontes):
    evidencias = defaultdict(set)
    for ano, raw in fontes.items():
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            texto = z.read(f"inf_trimestral_fii_ativo_{ano}.csv").decode("latin1")
            for r in csv.DictReader(io.StringIO(texto), delimiter=";", quoting=csv.QUOTE_NONE):
                if None in r or r["Codigo_Acao"] is None:
                    raise ValueError("Estrutura de ativos inválida")
                cnpj = re.sub(r"\D", "", r["CNPJ_Emissor"])
                for campo in ("Codigo_Acao", "Emissor", "Nome_Ativo"):
                    ticker = r[campo].strip().upper()
                    if re.fullmatch("[A-Z0-9]{4}11", ticker):
                        evidencias[cnpj].add(ticker)
    return evidencias


def preparar(fontes):
    fundos, atuais, hist = m.carteiras(m.ler_zip(raw, ano) for ano, raw in fontes.items())
    evidencias = codigos(fontes)
    informes, registros = [], []
    for f in fundos.itertuples(index=False):
        cnpj = f.CNPJ_Fundo_Classe
        candidatos = [t for t in evidencias[re.sub(r"\D", "", cnpj)]
                      if f.Codigo_ISIN.startswith("BR"+t[:4]+"CTF") and f.Mercado_Negociacao_Bolsa == "Sim"]
        ticker = candidatos[0] if len(candidatos) == 1 else None
        informes.append([cnpj, f.Data_Referencia, f.Versao, f.Nome_Fundo_Classe,
                         f.Codigo_ISIN, ticker, f.Mercado_Negociacao_Bolsa,
                         f.Segmento_Atuacao, f.Nome_Administrador])
    contagem = Counter(i[5] for i in informes)
    for i in informes:
        if contagem[i[5]] > 1:
            i[5] = None
    ocorrencias = Counter()
    for r in atuais.sort_values("Original").itertuples(index=False):
        chave = (r.CNPJ_Fundo_Classe, r.Nome_Imovel, m.normalizar(r.Endereco))
        ocorrencias[chave] += 1
        uid = hashlib.sha256(json.dumps([*chave, ocorrencias[chave]]).encode()).hexdigest()[:24]
        area = None if m.pd.isna(r.Area) else r.Area
        alertas = []
        if area is None:
            alertas.append("área ausente")
        elif area <= 0 or area >= 10000000:
            alertas.append("revisar área")
        geo = m.chave_geo(r.Endereco)
        if geo in m.SEM_ENDERECO:
            geo = None
            alertas.append("endereço inválido")
        if ocorrencias[chave] > 1:
            alertas.append("possível repetição")
        registros.append([uid, r.CNPJ_Fundo_Classe, r.Nome_Imovel, r.Endereco, geo,
                          r.Classe, area, ", ".join(alertas), r.Original])
    serie = hist.reset_index().astype(object).where(lambda df: df.notna(), None)
    stats = resumo(fundos, atuais, hist)
    stats["periodos_sem_imoveis"] = int((hist.total == 0).sum())
    return stats, {"informes": informes, "participacoes": registros,
                   "historico_v2": serie.values.tolist()}
