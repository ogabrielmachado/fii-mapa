"""Verifica a V2 pública sem seguir redirecionamentos nem usar credenciais."""
import http.client
import json
import re
from urllib.parse import urlsplit

SITE = "mapafiis.com"
IMAGEM = "/marca/mapa-fiis-512.png"
ACCESS = "mapafiis.cloudflareaccess.com"


def consultar(host, caminho):
    conexao = http.client.HTTPSConnection(host, timeout=7)
    try:
        conexao.request("GET", caminho, headers={"User-Agent": "MapaFIIs-Verificacao/2"})
        resposta = conexao.getresponse()
        return resposta.status, resposta.headers, resposta.read(4_000_000)
    finally:
        conexao.close()


def validar(get=consultar, lancamento=False):
    falhas = []

    def testar(caminho, regra, host=SITE):
        codigo = "indisponivel"
        try:
            codigo, cab, corpo = get(host, caminho)
            if regra(codigo, cab, corpo):
                print("FII_ok", host, caminho, codigo)
                return corpo
        except Exception as erro:
            codigo = type(erro).__name__
        print("FII_falha", host, caminho, codigo)
        falhas.append(caminho)
        return b""

    def pagina(status, cab, corpo, caminho=None):
        if lancamento and caminho:
            canonica = f'rel="canonical" href="https://{SITE}{caminho}"'.encode()
            url = f"https://{SITE}{caminho}"
            schema = re.search(rb'<script type="application/ld\+json">(.*?)</script>', corpo, re.S)
            if not schema:
                return False
            dados = json.loads(schema[1])
            if (dados.get("url") != url or dados.get("@type") != ("WebSite" if caminho == "/" else "WebPage")
                    or f'property="og:url" content="{url}"'.encode() not in corpo
                    or f'property="og:image" content="https://{SITE}{IMAGEM}"'.encode() not in corpo
                    or not re.search(rb'property="og:title" content="[^"]+"', corpo)
                    or not re.search(rb'property="og:description" content="[^"]+"', corpo)
                    or "noindex" in cab.get("X-Robots-Tag", "").lower()
                    or b'content="index, follow"' not in corpo
                    or corpo.count(b'rel="canonical"') != 1 or canonica not in corpo
                    or not re.search(rb'<title>[^<]+</title>', corpo)
                    or not re.search(rb'name="description" content="[^"]+"', corpo)):
                return False
        elif "noindex" not in cab.get("X-Robots-Tag", ""):
            return False
        return (status == 200 and b'id="root"' in corpo and b'type="module"' in corpo
                and cab.get("X-Frame-Options") == "DENY"
                and cab.get("X-Content-Type-Options") == "nosniff"
                and "frame-ancestors 'none'" in cab.get("Content-Security-Policy", "")
                )

    def protegido(status, cab, corpo):
        destino = urlsplit(cab.get("Location", ""))
        return status == 302 and destino.scheme == "https" and destino.netloc == ACCESS

    robots = b'User-agent: *\nDisallow: /\nAllow: /ads.txt$\n\nUser-agent: Mediapartners-Google\nUser-agent: Google-Display-Ads-Bot\nDisallow: /api\nDisallow: /admin\n'
    if lancamento:
        robots = b'User-agent: *\nDisallow: /api\nDisallow: /admin\n\nSitemap: https://mapafiis.com/sitemap.xml\n'
    testar("/robots.txt", lambda s,h,b: s == 200 and b.splitlines() == robots.splitlines())
    testar("/ads.txt", lambda s,h,b: s == 200 and h.get("Content-Type", "").startswith("text/plain")
           and b.strip() == b'google.com, pub-5841701274777050, DIRECT, f08c47fec0942fa0')
    publicas = ("/", "/fundos", "/comparar", "/sobre", "/metodologia", "/privacidade", "/termos", "/contato")
    if lancamento:
        testar(IMAGEM, lambda s,h,b: s == 200 and h.get("Content-Type", "").startswith("image/png")
               and b.startswith(b"\x89PNG\r\n\x1a\n") and b[16:24] == b"\0\0\x02\0"*2)
        from xml.etree import ElementTree
        def mapa(s, h, b):
            ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
            raiz = ElementTree.fromstring(b)
            return (s == 200 and raiz.tag == ns+"urlset"
                    and h.get("Content-Type", "").startswith("application/xml")
                    and [x.text for x in raiz.iter(ns+"loc")] == ["https://"+SITE+p for p in publicas])
        testar("/sitemap.xml", mapa)
        for caminho in ("/fundos?q=teste", "/salvos"):
            testar(caminho, pagina)
    else:
        testar("/sitemap.xml", lambda s,h,b: s == 404 and b'id="root"' not in b)
    inicio = testar("/", lambda s,h,b: pagina(s,h,b,"/") and
                    b'<meta name="google-adsense-account" content="ca-pub-5841701274777050"' in b.split(b'</head>')[0])
    for caminho in ("/fundo/HGLG11", "/carteira"):
        testar(caminho, pagina)
    for caminho in publicas[1:]:
        testar(caminho, lambda s,h,b: pagina(s,h,b,caminho) and
               (lancamento or b'name="robots" content="noindex, nofollow"' in b))
    modulo = re.search(rb'src="(/assets/index-[\w-]+\.js)"', inicio)
    if modulo:
        testar(modulo[1].decode(), lambda s, h, b: s == 200 and
               "javascript" in h.get("Content-Type", "") and b and b"workers.dev" not in b)
    else:
        print("FII_falha modulo ausente")
        falhas.append("modulo")
    for rota in ("saude", "pontos", "imoveis", "fundos", "tipos"):
        testar("/api/v1/" + rota, lambda s, h, b: s == 403)
    for caminho in ("/admin", "/admin/enderecos", "/api/admin/status"):
        testar(caminho, protegido)
    rota = "/fundos?q=teste"
    for host in ("www." + SITE, "fii-mapa-v2-staging.gabrielmachado.workers.dev"):
        testar(rota, lambda s, h, b: s == 307 and h.get("Location") == "https://" + SITE + rota, host)
    return int(bool(falhas))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--lancamento", action="store_true")
    raise SystemExit(validar(lancamento=parser.parse_args().lancamento))
