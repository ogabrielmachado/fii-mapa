"""Indícios textuais de uso. Nunca atribui a um imóvel o segmento do fundo."""
import re
from collections import Counter, defaultdict
from decimal import Decimal

from enderecos import simples

PADROES = {
    "rural": r"fazendas?|imov(?:el|eis) rura(?:l|is)|terrenos? rura(?:l|is)|propriedades? rura(?:l|is)|areas? rura(?:l|is)",
    "comercial": r"shopping(?:s| center)?|escritorios?|lojas?|salas? comercia(?:l|is)|lajes? corporativas?|agencias? bancarias?|edificio comercial",
    "logístico": r"logistic[oa]s?|centros? de distribuicao",
    "residencial": r"residencia(?:l|is)|apartamentos?|habitaciona(?:l|is)",
}
REGRAS = {tipo: re.compile(r"\b(?:" + padrao + r")\b") for tipo, padrao in PADROES.items()}


def classificar(nome, descricao):
    textos = [simples(nome), simples(descricao)]
    indicios = {tipo for tipo, regra in REGRAS.items() if any(regra.search(t) for t in textos)}
    if not indicios:
        return "sem indicação"
    if len(indicios) > 1 or any(re.search(r"\b(?:nao|sem|exceto|proximo|vizinho)\b", t) for t in textos):
        return "ambíguo"
    return indicios.pop()


def alerta(area):
    if not area:
        return "ausente"
    valor = Decimal(area.replace(",", "."))
    if not valor.is_finite():
        raise ValueError("Área não finita")
    if valor <= 0:
        return "zero" if not valor else "negativa"
    if valor >= 10_000_000:
        return "revisar escala"
    return "sem alerta"


def indicadores(linhas):
    grupos = defaultdict(Counter)
    fundos = defaultdict(set)
    for linha, area in linhas:
        tipo = classificar(linha.Nome_Imovel, linha.Outras_Caracteristicas_Relevantes)
        grupos[tipo][alerta(area)] += 1
        fundos[tipo].add(linha.CNPJ_Fundo_Classe)
    total = sum(sum(c.values()) for c in grupos.values())
    resultado = {}
    for tipo, contagem in sorted(grupos.items()):
        n = sum(contagem.values())
        resultado[tipo] = dict(registros=n, percentual_registros=round(100*n/total, 2),
                               fundos_distintos=len(fundos[tipo]), areas=dict(contagem),
                               revisar_area=n-contagem["sem alerta"])
    return resultado
