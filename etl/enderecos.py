"""Interpretação para consulta. Nunca substitui o endereço ou a chave persistida."""
import re
import unicodedata
from typing import NamedTuple

ESTADOS = {
    "acre": "ac", "alagoas": "al", "amapa": "ap", "amazonas": "am",
    "bahia": "ba", "ceara": "ce", "distrito federal": "df", "espirito santo": "es",
    "goias": "go", "maranhao": "ma", "mato grosso": "mt", "mato grosso do sul": "ms",
    "minas gerais": "mg", "para": "pa", "paraiba": "pb", "parana": "pr",
    "pernambuco": "pe", "piaui": "pi", "rio de janeiro": "rj", "rio grande do norte": "rn",
    "rio grande do sul": "rs", "rondonia": "ro", "roraima": "rr", "santa catarina": "sc",
    "sao paulo": "sp", "sergipe": "se", "tocantins": "to",
}
UFS = set(ESTADOS.values())
VIAS = {"av": "avenida", "r": "rua", "al": "alameda", "estr": "estrada",
        "pça": "praça", "pc": "praça", "tv": "travessa", "rod": "rodovia"}
CEP = re.compile(r"\b(?:cep[.: ]*\s*)?(\d{2})\.?(\d{3})[ -]?(\d{3})\b")
NUMERO = re.compile(r"^([^ ,]+ [^,]+?)(?:,\s*|\s+)(?:n(?:[.º°ªo]+|[uú]mero)?\s*)?(\d{1,3}\.\d{3}|\d{1,6})(?=$|[, ])")
VIA = re.compile(r"^(rua|avenida|alameda|estrada|praça|travessa|praia|largo|via) .+")


class Analise(NamedTuple):
    categoria: str
    consulta: tuple[str, str, str, str] | None = None
    cep: str | None = None


def texto(valor):
    s = unicodedata.normalize("NFC", valor or "").casefold()
    return " ".join(s.replace("–", "-").replace("—", "-").split())


def simples(valor):
    return "".join(c for c in unicodedata.normalize("NFD", texto(valor))
                   if not unicodedata.combining(c))


def logradouro(valor):
    s = texto(valor)
    return re.sub(r"^(av|r|al|estr|pça|pc|tv|rod)(?:\.\s*|\s+)",
                  lambda m: VIAS[m[1]] + " ", s)


def analisar(valor):
    s = texto(valor)
    if not s or len(s) > 600:
        return Analise("inválido")
    ceps = {"".join(m.groups()) for m in CEP.finditer(s)}
    if len(ceps) > 1:
        return Analise("ambíguo")
    cep = next(iter(ceps), None)
    # Preservar a fronteira do município em "229-Santana-CEP: ...-São Paulo-SP".
    s = re.sub(r"(, *\d{1,6})-([a-zà-ÿ ]+)-cep[.: ]*\d{5}-\d{3}-"
               r"(?=[a-zà-ÿ ]+-[a-z]{2}(?:-sala \d{1,6})?$)", r"\1, \2, ", s)
    s = CEP.sub("", s).strip(" ,.-")
    if cep:
        s = re.sub(r"[-, ]*\(\s*\)$", "", s)
    s = re.sub(r"([a-zà-ÿ]) +\(([a-z]{2})\)$", r"\1/\2", s)
    s = re.sub(r"[, ]+brasil$", "", s).strip(" ,.-")
    s = re.sub(r"^na (?=avenida |rua |alameda |travessa |praça )", "", s)
    s = re.sub(r"^praca ", "praça ", s)
    s = logradouro(s)
    if re.search(r"^(?:rodovia |[a-z]{2}[- ]?\d{3}\b)|\bkm\s*\d", s):
        return Analise("rodovia ou km", None, cep)
    if re.search(r"\b(?:s\s*/\s*n|sem n[uú]mero)\b|\bs/n[º°]", s):
        return Analise("sem número", None, cep)

    # Complementos e campos vazios da CVM não identificam o número do imóvel.
    if re.search(r"(?:^|, *)s[. ]*n[.º°]*(?=,|$)|\bsem n[.º°]*(?=,|$)", s):
        return Analise("sem número", None, cep)
    if re.search(r"(?:^|, *)(?:n[aã]o (?:informad[oa]|declarad[oa])|ignorado|n/?a)(?=,|$)", s):
        return Analise("campo não informado", None, cep)

    # Exigir o marcador explícito para não interpretar uma cidade como estado.
    estado = re.search(r"(?:, *| +- +)(?:do )?estado d[aeo] ([a-zà-ÿ ]+)$", s)
    if estado:
        uf = ESTADOS.get(simples(estado[1]))
        if not uf:
            return Analise("UF ausente ou inválida", None, cep)
        s = s[:estado.start()] + "/" + uf

    # Alguns informes acrescentam a unidade depois da UF.
    fim = re.search(r"[,/ -]+([a-z]{2})(?:[. ]*_[^,;/]*|\s*\(\d+[ºª]? andar\)|\s*-\s*(?:sala|unid\.?) \d{1,6})?$", s)
    if not fim or fim[1] not in UFS:
        return Analise("UF ausente ou inválida", None, cep)
    corpo = s[:fim.start()]
    if cep:
        corpo = re.sub(r", *-(?=munic[ií]pio d[aeo] )", ", ", corpo)
    # Aceitar o número isolado antes de um município composto sem vírgula.
    # Não dividir nomes hifenizados nem usar sufixos de unidade como número.
    corpo = re.sub(r"(, *\d{1,6}) +([a-zà-ÿ]{2,}(?: [a-zà-ÿ]{2,})+)$",
                   r"\1, \2", corpo)
    # Delimitadores colados em "706-Jd. Paulista-São Paulo" e "18-Centro - Belo Horizonte".
    corpo = re.sub(r"(, *\d{1,6})-(jd\. [a-zà-ÿ ]+)-(?=[a-zà-ÿ ]+$)", r"\1, \2, ", corpo)
    corpo = re.sub(r"(, *\d{1,6})-(?=[a-zà-ÿ]{2,}(?: [a-zà-ÿ]+)*(?: g\d)?(?: *- +| +- *|$))",
                   r"\1, ", corpo)
    # Formato "Rua A, 70. Centro. Rio de Janeiro - RJ".
    corpo = re.sub(r"^([a-zà-ÿ '-]+, [1-9]\d{0,5})\. ([a-zà-ÿ '-]{2,60})\. "
                   r"([a-zà-ÿ '-]{2,65})$", r"\1. \2, \3", corpo)
    partes = re.split(r"\s*,\s*|\s+-\s*|\s*-\s+", corpo)
    cidade = re.sub(r"^(?:(?:na|nesta|da|do) )?(?:cidade|munic[ií]pio) d[aeo] ", "", partes[-1])
    if ". " in cidade:
        cidade = cidade.rsplit(". ", 1)[1]
    if (len(partes) < 2 or cidade in UFS or cidade.startswith(("bairro ", "freguesia "))
            or not re.fullmatch(r"[a-zà-ÿ][a-zà-ÿ '.’-]{1,65}", cidade)):
        return Analise("município incerto", None, cep)

    frente = ", ".join(partes[:-1])
    if not VIA.match(frente):
        return Analise("logradouro incerto", None, cep)
    # Em alguns informes o número encerra o logradouro e reaparece no campo
    # seguinte. Só conciliar campos idênticos no formato com CEP e bairro.
    if cep:
        frente = re.sub(
            r"^([a-zà-ÿ '.’-]+),? ([1-9]\d{0,5}), \2, "
            r"(?=sem complemento, [a-zà-ÿ '.’-]+$)", r"\1, \2, ", frente)
    # Ponto seguido de espaço separa um bairro textual, nunca milhares.
    frente = re.sub(r"^([a-zà-ÿ '.’-]+, [1-9]\d{0,5})\. "
                    r"(?=[a-zà-ÿ][a-zà-ÿ '-]{1,60}(?:, [a-zà-ÿ '-]{2,60})?$)", r"\1, ", frente)
    # O primeiro número de "Rua 7 de Setembro, 120" faz parte do nome.
    m = NUMERO.match(frente)
    if (not m or not VIA.fullmatch(m[1]) or "," in m[1]
            or (m[1][-1].isdigit() and not frente[m.end(1):].startswith(","))):
        return Analise("número incerto", None, cep)
    rua, numero = m[1], m[2].replace(".", "")
    resto = frente[m.end():].strip(" ,")
    resto = re.sub(r"^\d+[º°o]?\s+andar\b,?\s*", "", resto)
    if (rua.count("(") != rua.count(")")
            or re.search(r"\b(?:com|e) (?:rua|avenida|av\.|alameda|estrada|travessa)\s", rua)
            or re.search(r"\besquina\b", frente)):
        return Analise("ambíguo", None, cep)
    if (not int(numero) or re.match(r"^(?:de |do |da |até |ao |aos )", resto)
            or re.search(r"\b(?:km|quadra|lote|sala|bloco|andar|apto|loja|torre)\s*\d", rua)
            or re.search(r"\b(?:lote|quadra|bloco|sala|apto|andar|torre|cep)$", rua)
            or re.match(r"^(?:\d|[a-z]$|[a-z],|(?:e|a|ou) \d|n[º°.]?\s*\d)", resto)
            or re.search(r"\b(?:rua|avenida|av\.|rodovia|estrada|alameda)\s", resto)):
        return Analise("ambíguo", None, cep)
    return Analise("elegível", (rua, numero, cidade, fim[1]), cep)
