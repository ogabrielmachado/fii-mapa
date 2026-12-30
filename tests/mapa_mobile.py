"""Ensaio optativo com dados fictícios, build local e mosaicos simulados ou --real para OpenStreetMap."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import sys
from collections import Counter
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

class Local(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory="frontend/dist-staging")

    def log_message(self, *args):
        pass

    def do_GET(self):
        path = urlsplit(self.path).path
        if not path.startswith('/api/'):
            return super().do_GET()
        item = dict(id="a"*24, nome="Edifício Central", fundo="Fundo exemplo",
                    ticker="ABCD11", cnpj="0", lat=-23.55, lon=-46.63,
                    referencia="2026-09-30", endereco="São Paulo, SP", precisao="Edificação")
        data = [] if path.endswith('/tipos') else dict(itens=[item], mais=False)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

with ThreadingHTTPServer(("127.0.0.1", 0), Local) as server, sync_playwright() as pw:
    Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    page = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True)
    page.set_default_timeout(15000)
    tiles = []
    niveis = Counter()
    def contar(req):
        url = urlsplit(req.url)
        if url.hostname == 'tile.openstreetmap.org':
            niveis[url.path.split('/')[1]] += 1
    page.on("request", contar)
    real = '--real' in sys.argv
    lento = '--lento' in sys.argv
    assert not (real and lento)
    pendentes = []
    if not real:
        page.route("https://tile.openstreetmap.org/**",lambda r:pendentes.append(r) if lento else r.fulfill(
            content_type="image/svg+xml",body='<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#cde6e1"/></svg>'))
    page.on("response", lambda r: tiles.append(r.status) if urlsplit(r.url).hostname=="tile.openstreetmap.org" else None)
    page.on("requestfailed", lambda r: tiles.append(r.failure) if urlsplit(r.url).hostname=="tile.openstreetmap.org" else None)
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.locator(".registro").wait_for()
    assert not niveis and not page.locator(".leaflet-container").count()
    page.get_by_text("Ver mapa", exact=True).evaluate("""b=>b.addEventListener('click',()=>performance.mark('abrir'))""")
    page.get_by_text("Ver mapa", exact=True).tap()
    page.locator(".leaflet-marker-icon").first.wait_for()
    assert page.get_by_role("region", name="Mapa interativo de imóveis").is_visible()
    print("Marcador (ms)", round(page.evaluate("performance.measure('marcador','abrir').duration")))
    try:
        if lento:
            aviso = page.locator(".avisoBase")
            aviso.get_by_text("Mapa de fundo demorando").wait_for()
            assert page.locator(".leaflet-marker-icon").first.is_visible()
            aviso.screenshot(path="/tmp/aviso-mapa.png")
            for rota in pendentes:
                rota.abort()
            aviso.get_by_text("Mapa de fundo indisponível").wait_for()
            lento = False
            aviso.get_by_role("button").tap()
            aviso.wait_for(state="detached")
        page.wait_for_function("""() => {
          const imagens = [...document.querySelectorAll('.leaflet-tile')];
          return imagens.length && imagens.every(i=>i.complete);
        }""")
        page.wait_for_timeout(500)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator(".leaflet-tile-loaded").count() == page.locator(".leaflet-tile").count() > 0
        assert not page.get_by_role("button", name="Recarregar fundo do mapa").count()
        if not real:
            assert set(niveis) == {"16"}, niveis
        print("Última resposta (ms)", page.evaluate("""() => Math.round(Math.max(...performance.getEntriesByType('resource')
            .filter(r=>r.name.startsWith('https://tile.openstreetmap.org/')).map(r=>r.responseEnd))
            -performance.getEntriesByName('abrir')[0].startTime)"""))
        if not lento:
            marcador = page.locator(".leaflet-marker-icon").first
            marcador.focus()
            marcador.press("Enter")
            dialogo = page.get_by_role("dialog", name="1 registro · 1 fundo")
            dialogo.wait_for(timeout=4000)
            page.keyboard.press("Escape")
            dialogo.wait_for(state="hidden", timeout=4000)
            assert marcador.evaluate("m => document.activeElement === m")
            page.get_by_text("Ver lista", exact=True).tap()
            page.locator(".registro").wait_for()
            assert not page.locator(".leaflet-container").count()
    finally:
        print("Real" if real else "Simulado", niveis, Counter(tiles))
        page.screenshot(path="/tmp/mapa-mobile.png")
        browser.close()
        server.shutdown()
