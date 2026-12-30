from collections import Counter

from enderecos import analisar
from revisar_geo import grupo


def resumir(linhas):
    resultados = {}
    grupos = Counter()
    chaves = Counter()
    participacoes = Counter()
    for linha in linhas:
        dados = analisar(linha["chave"])
        if not dados.consulta:
            raise ValueError("Chave sem endereço consultável")
        identidade = grupo(dados.consulta)
        estado = linha["precisao"]
        lat, lon = linha["lat"], linha["lon"]
        if estado == "Edificação":
            if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("Coordenadas inválidas")
        elif estado not in ("Sem confirmação", "Falha técnica") or lat is not None or lon is not None:
            raise ValueError("Estado incompatível com as coordenadas")
        resposta = estado, lat, lon
        if identidade not in resultados:
            resultados[identidade] = resposta
            grupos[estado] += 1
        elif resultados[identidade] != resposta:
            raise ValueError("Respostas divergentes para o mesmo grupo")
        chaves[estado] += 1
        participacoes[estado] += linha["n"]
    return {e: (grupos[e], chaves[e], participacoes[e]) for e in grupos}
