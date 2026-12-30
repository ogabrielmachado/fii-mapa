"""Prévia local da primeira etapa de indexação. Não grava nos ativos da V2."""
from xml.etree import ElementTree as ET

SITE = "https://mapafiis.com"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
# Rotas públicas sem filtros ou identificadores pessoais. Fichas dependem de
# validação da carga e da renderização com Turnstile antes de entrar na lista.
PAGINAS = ("/", "/fundos", "/comparar", "/sobre", "/metodologia",
           "/privacidade", "/termos", "/contato")


def gerar():
    raiz = ET.Element("urlset", xmlns=NS)
    for rota in PAGINAS:
        item = ET.SubElement(raiz, "url")
        ET.SubElement(item, "loc").text = SITE + rota
    ET.indent(raiz)
    return ET.tostring(raiz, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    import sys
    sys.stdout.buffer.write(gerar() + b"\n")
