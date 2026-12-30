"""Compara coordenadas de todas as páginas da API de homologação."""

import argparse
import json
import os
import re
from collections import Counter

import requests

URL = "https://mapafiis.com/api/v1/imoveis"


def interno(rota, dados):
    with requests.Session() as sessao:
        sessao.trust_env = False
        resposta = sessao.post("http://127.0.0.1:8789/" + rota, json=dados,
                                timeout=20, allow_redirects=False)
        if resposta.status_code != 200:
            raise ValueError("Origem local indisponível")
        return resposta.json()


def mapa(filtro, local=False):
    linhas = {}
    for pagina in range(1, 501):
        params = {"pagina": pagina, **filtro}
        if local:
            caixa = [float(v) for v in filtro.get("bbox", "-180,-90,180,90").split(",")]
            pagina_local = interno("mapa", {**params, "bbox": caixa})
            dados = {"itens": pagina_local[:30], "mais": len(pagina_local) > 30}
        else:
            resposta = requests.get(URL, params=params, timeout=20, allow_redirects=False)
            resposta.raise_for_status()
            if resposta.headers.get("x-mapa-origem") != "oci":
                raise ValueError(f"Origem esperada oci não confirmada na página {pagina}")
            dados = resposta.json()
        for item in dados["itens"]:
            chave = item["id"]
            if chave in linhas:
                raise ValueError(f"Participação repetida em {filtro}")
            lat, lon = item["lat"], item["lon"]
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError(f"Coordenada inválida em {filtro}")
            linhas[chave] = (lat, lon)
        if dados["mais"] is False:
            if not linhas:
                raise ValueError(f"Mapa vazio em {filtro}")
            return linhas
    raise ValueError("Limite de páginas excedido")


def comparar(antes, depois):
    if not antes:
        raise ValueError("Referência vazia")
    removidas = len(antes.keys() - depois.keys())
    alteradas = sum(tuple(antes[k]) != depois[k] for k in antes.keys() & depois.keys())
    novos = set(depois.values()) - {tuple(ponto) for ponto in antes.values()}
    print("Novas participações", len(depois.keys() - antes.keys()), "Novos pontos", len(novos),
          "Removidas", removidas, "Alteradas", alteradas)
    return not (removidas or alteradas)


def resumo(local=False):
    if local:
        dados = interno("pontos", {"bbox": [-74, -34, -28, 6]})
        dados["total"] = sum(p["registros"] for p in dados["pontos"])
    else:
        resposta = requests.get(URL.rsplit("/", 1)[0] + "/pontos", timeout=20, allow_redirects=False)
        resposta.raise_for_status()
        if resposta.headers.get("x-mapa-origem") != "oci":
            raise ValueError("Origem do resumo inválida")
        dados = resposta.json()
    if not re.fullmatch("[a-f0-9]{64}", dados["carga"]):
        raise ValueError("Versão da carga inválida")
    pontos = {}
    for p in dados["pontos"]:
        coordenada = (p["lat"], p["lon"])
        if coordenada in pontos or type(p["registros"]) is not int or p["registros"] <= 0:
            raise ValueError("Ponto repetido ou contagem inválida")
        pontos[coordenada] = p["registros"]
    if sum(pontos.values()) != dados["total"]:
        raise ValueError("Total divergente")
    return dados["carga"], pontos


def conferir(*, salvar=None, referencia=None, compactos=False, carga_esperada=None, local=False):
    filtros = {}
    if carga_esperada is not None:
        if not re.fullmatch("[a-f0-9]{64}", carga_esperada):
            raise ValueError("Identificador de carga inválido")
        compactos = True
    if compactos:
        carga, pontos = resumo(local)
        print("Carga", carga)
        if carga_esperada is not None and carga != carga_esperada:
            print("A carga mudou. Não é possível isolar o efeito do lote.")
            return False
        filtros["carga"] = carga
    todos = mapa({"localizados": 1, **filtros}, local)
    brasil = mapa({"bbox": "-74,-34,-28,6", **filtros}, local)
    for nome, registros in (("localizados", todos), ("recorte", brasil)):
        print(nome, len(registros), "participações em", len(set(registros.values())), "pontos")
    diferentes = sum(todos[k] != brasil[k] for k in todos.keys() & brasil.keys())
    print("Só localizados", len(todos.keys() - brasil.keys()), "Só recorte", len(brasil.keys() - todos.keys()),
          "Coordenadas divergentes", diferentes)
    if todos != brasil:
        return False
    if compactos:
        esperado = Counter(todos.values())
        divergentes = sum(esperado[k] != pontos.get(k) for k in esperado.keys() | pontos.keys())
        print("Locais com contagens divergentes", divergentes)
        if divergentes:
            return False
    if referencia:
        with open(referencia, encoding="utf-8") as arquivo:
            return comparar(json.load(arquivo), todos)
    if salvar:
        with open(salvar, "x", encoding="utf-8",
                  opener=lambda path, flags: os.open(path, flags, 0o600)) as arquivo:
            json.dump(todos, arquivo)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Na VM, conferir a origem interna sem passar pelo Worker")
    parser.add_argument("--compactos", action="store_true", help="Comparar /pontos por coordenada na mesma carga")
    parser.add_argument("--carga-esperada", help="Exigir a carga da medição anterior e conferir os pontos compactos")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--salvar", help="Criar arquivo de referência antes do lote")
    grupo.add_argument("--referencia", help="Conferir preservação após o lote")
    raise SystemExit(0 if conferir(**vars(parser.parse_args())) else 1)
