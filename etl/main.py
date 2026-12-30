"""Leitura dos informes da CVM e validação geográfica para o PostgreSQL."""
import csv
import io
import os
import re
import time
import zipfile
from collections import defaultdict
from datetime import date

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()
CNPJ = "CNPJ_Fundo_Classe"
DATA = "Data_Referencia"
VERSAO = "Versao"
CHAVE = [CNPJ, DATA, VERSAO]
CVM = "https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS"
HTTP = requests.Session()


def ler_zip(content, ano):
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        def ler(tipo, campos):
            raw = z.read(f"inf_trimestral_fii_{tipo}_{ano}.csv")
            linhas = raw.splitlines()
            if not linhas or any(l.count(b";") != linhas[0].count(b";") for l in linhas[1:] if l.strip()):
                raise ValueError(f"Colunas inconsistentes em {tipo} {ano}")
            with io.BytesIO(raw) as arquivo:
                df = pd.read_csv(arquivo, sep=";", encoding="latin1", dtype=str,
                                  quoting=csv.QUOTE_NONE, keep_default_na=False)
            if str(ano) in {"2016", "2017", "2018", "2019", "2020"}:
                aliases = {"CNPJ_Fundo": CNPJ, "Nome_Fundo": "Nome_Fundo_Classe"}
                if any(a in df and b in df for a, b in aliases.items()):
                    raise ValueError("Colunas de identificação ambíguas")
                df = df.rename(columns=aliases)
            if df.empty or not set(CHAVE + campos).issubset(df) or len(df) != sum(bool(l.strip()) for l in linhas[1:]):
                raise ValueError(f"Esquema ou contagem inválida em {tipo}")
            if tipo == "imovel":
                df["Original"] = [l.decode("latin1") for l in linhas[1:] if l.strip()]
            for col in df:
                if col == "Original":
                    continue
                df[col] = df[col].str.strip()
            df[VERSAO] = pd.to_numeric(df[VERSAO], errors="raise")
            df[DATA] = pd.to_datetime(df[DATA], format="%Y-%m-%d").dt.strftime("%Y-%m-%d")
            if df[CHAVE].isna().any().any() or (df[CNPJ] == "").any():
                raise ValueError("Identificação incompleta no informe")
            return df
        return (ler("geral", ["Nome_Fundo_Classe"]),
                ler("imovel", ["Nome_Imovel", "Endereco", "Area", "Classe"]))


def baixar():
    atual = date.today().year
    for ano in (atual - 1, atual):
        r = HTTP.get(f"{CVM}/inf_trimestral_fii_{ano}.zip", timeout=120)
        if ano == atual and r.status_code == 404:
            print("Arquivo do ano corrente ainda indisponível")
            continue
        r.raise_for_status()
        yield ler_zip(r.content, ano)


def carteiras(arquivos):
    gerais, imoveis = zip(*arquivos)
    documentos = pd.concat(gerais)
    if documentos.duplicated(CHAVE).any():
        raise ValueError("Revisão duplicada")
    todos = pd.concat(imoveis).merge(documentos[CHAVE], how="left", on=CHAVE, indicator=True)
    if (todos["_merge"] != "both").any():
        raise ValueError("Imóvel sem informe correspondente")
    informes = documentos.sort_values(CHAVE).drop_duplicates([CNPJ, DATA], keep="last")
    ativos = todos.drop(columns="_merge").merge(informes[CHAVE], on=CHAVE)
    ativos["Area"] = pd.to_numeric(ativos.Area.str.replace(",", ".").replace("", None), errors="raise")
    grupos = ativos.groupby([CNPJ, DATA])["Area"]
    historico = informes.set_index([CNPJ, DATA])[[VERSAO]].copy()
    historico["total"] = grupos.size().reindex(historico.index, fill_value=0)
    historico["area"] = grupos.sum(min_count=1)
    historico["com_area"] = grupos.count().reindex(historico.index, fill_value=0)
    ultimos = informes.drop_duplicates(CNPJ, keep="last")
    atuais = ativos.merge(ultimos[CHAVE], on=CHAVE)
    if atuais.empty or (ultimos.Nome_Fundo_Classe == "").any():
        raise ValueError("Carteira vazia ou fundo sem nome")
    return ultimos, atuais, historico


def valido(lat, lon):
    return lat is not None and lon is not None and -34 <= lat <= 6 and -74 <= lon <= -28


class CotaEsgotada(Exception):
    pass


def geocode(endereco, validar=None):
    params = dict(text=endereco, filter="countrycode:br", lang="pt", format="json",
                  limit=3, apiKey=os.environ["GEOAPIFY_API_KEY"])
    # Uma chamada por endereço. Nunca inclua a URL com a chave nos logs.
    time.sleep(0.25)
    try:
        r = HTTP.get("https://api.geoapify.com/v1/geocode/search",
                     params=params, timeout=15, allow_redirects=False)
        if r.status_code == 429:
            raise CotaEsgotada
        r.raise_for_status()
        results = r.json()["results"]
    except (requests.RequestException, ValueError, KeyError, TypeError):
        raise RuntimeError("Erro na Geoapify. Verifique a chave e o serviço.") from None
    for item in results:
        # Use apenas a fonte creditada no mapa. Não confunda rua com imóvel.
        if (item.get("country_code") != "br"
                or item.get("datasource", {}).get("sourcename") != "openstreetmap"
                or item.get("result_type") not in ("building", "amenity")
                or item.get("rank", {}).get("confidence", 0) < 0.8):
            continue
        lat, lon = item.get("lat"), item.get("lon")
        if valido(lat, lon) and (validar is None or validar(item)):
            return lat, lon
    return None, None


def normalizar(valor):
    return " ".join(valor.split()).casefold()


def chave_geo(endereco):
    # O andar identifica a unidade, mas não altera a posição do edifício.
    texto = normalizar(endereco)
    texto = re.sub(r"\s*\(\d+º?\s+andar\)$", "", texto)
    return re.sub(r"/([a-z]{2})$", r", \1", texto)


SEM_ENDERECO = {"", "-", "n/a", "não possui informação apresentada", "não informado"}
