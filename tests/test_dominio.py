import io
import unittest
from contextlib import redirect_stdout
from scripts.conferir_dominio import validar, SITE


def resposta(host, caminho):
    if host != SITE:
        return 307, {"Location": "https://" + SITE + caminho}, b""
    if caminho == "/robots.txt":
        return 200, {}, b'User-agent: *\nDisallow: /\nAllow: /ads.txt$\n\nUser-agent: Mediapartners-Google\nUser-agent: Google-Display-Ads-Bot\nDisallow: /api\nDisallow: /admin\n'
    if caminho == "/ads.txt":
        return 200, {"Content-Type": "text/plain"}, b'google.com, pub-5841701274777050, DIRECT, f08c47fec0942fa0\n'
    if caminho == "/sitemap.xml":
        return 404, {}, b""
    if caminho.startswith(("/admin", "/api/admin")):
        return 302, {"Location": "https://mapafiis.cloudflareaccess.com/login?token=privado"}, b""
    if caminho.startswith("/api/v1/"):
        return 403, {}, b""
    if caminho.startswith("/assets/"):
        return 200, {"Content-Type": "application/javascript"}, b"export {}"
    headers = {"X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff",
               "Content-Security-Policy": "frame-ancestors 'none'", "X-Robots-Tag": "noindex, nofollow"}
    return 200, headers, b'<meta name="google-adsense-account" content="ca-pub-5841701274777050"><meta name="robots" content="noindex, nofollow"><div id="root"></div><script type="module" src="/assets/index-abc.js"></script>'


class Dominio(unittest.TestCase):
    def executar(self, get):
        saida = io.StringIO()
        with redirect_stdout(saida):
            resultado = validar(get)
        self.assertNotIn("privado", saida.getvalue())
        return resultado

    def test_publicacao(self):
        self.assertEqual(self.executar(resposta), 0)

    def test_cabecalhos(self):
        status, headers, corpo = resposta(SITE, "/fundos")
        for chave in headers:
            incompletos = headers.copy()
            del incompletos[chave]
            with self.subTest(chave=chave):
                self.assertEqual(self.executar(lambda h, p: (status, incompletos, corpo)
                                                if h == SITE and p == "/fundos" else resposta(h, p)), 1)

    def test_falhas(self):
        for alvo, retorno in [
            ("/ads.txt", (200, {"Content-Type": "text/plain"}, b"outro editor")),
            ("/", (200, {}, b'<div id="root"></div><script type="module" src="/assets/index-abc.js"></script>')),
            ("/robots.txt", (200, {}, b"User-agent: *\nAllow: /")),
            ("/sitemap.xml", (200, {}, b"index")),
            ("/sobre", (200, {}, b'<div id="root"></div><script type="module"></script>')),
            ("/privacidade", (404, {}, b"")),
            ("/admin", (200, {}, b"privado")),
            ("/api/admin/status", (302, {"Location": "https://example.org/?token=privado"}, b"")),
            ("/api/v1/saude", (200, {}, b"{}")),
            ("/api/v1/pontos", (200, {}, b"privado")),
            ("/assets/index-abc.js", (200, {"Content-Type": "text/html"}, b"privado")),
            ("/fundos?q=teste", (307, {"Location": "https://mapafiis.com/fundos"}, b"")),
        ]:
            with self.subTest(alvo=alvo):
                self.assertEqual(self.executar(lambda h, p: retorno if p == alvo else resposta(h, p)), 1)

    def test_lancamento(self):
        from scripts.sitemap_v2 import gerar, PAGINAS
        from scripts.conferir_dominio import IMAGEM
        from pathlib import Path
        import json

        def publicado(host, caminho):
            if caminho == IMAGEM:
                return 200, {"Content-Type": "image/png"}, (Path(__file__).resolve().parents[1] / ("frontend/public"+IMAGEM)).read_bytes()
            if caminho == "/robots.txt":
                return 200, {}, b'User-agent: *\nDisallow: /api\nDisallow: /admin\n\nSitemap: https://mapafiis.com/sitemap.xml\n'
            if caminho == "/sitemap.xml":
                return 200, {"Content-Type": "application/xml"}, gerar()
            status, cab, corpo = resposta(host, caminho)
            if caminho in PAGINAS:
                del cab["X-Robots-Tag"]
                url = f"https://{SITE}{caminho}"
                dados = json.dumps({"url": url, "@type": "WebSite" if caminho == "/" else "WebPage"})
                corpo += (f'<script type="application/ld+json">{dados}</script>'
                          f'<meta property="og:url" content="{url}">'
                          f'<meta property="og:image" content="https://{SITE}{IMAGEM}">'
                          '<meta property="og:title" content="Mapa FIIs">'
                          '<meta property="og:description" content="Teste">').encode()
                corpo = corpo.replace(b"noindex, nofollow", b"index, follow")
                corpo += (f'<title>Mapa FIIs</title><meta name="description" content="Teste">'
                          f'<link rel="canonical" href="https://{SITE}{caminho}">').encode()
            return status, cab, corpo

        with redirect_stdout(io.StringIO()):
            self.assertEqual(validar(publicado, True), 0)
            for rota in ("/sobre", "/robots.txt", "/sitemap.xml", IMAGEM):
                self.assertEqual(validar(lambda h,p: resposta(h,p) if p == rota else publicado(h,p), True), 1)
