"""Testes no build local ou em homologação, com a API pública da V2."""
import argparse
import subprocess
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--staging", action="store_true")
publico = "https://mapafiis.com"
base = publico if parser.parse_args().staging else "http://localhost:8787"


def ler(route):
    req = route.request
    assert req.method == "GET" and req.url.startswith(base + "/")
    resposta = subprocess.check_output([
        "curl", "-q", "-fsS", "--max-time", "15", "--retry", "2", "-w",
        "\n%{content_type}", publico + req.url[len(base):],
    ])
    corpo, tipo = resposta.rsplit(b"\n", 1)
    route.fulfill(content_type=tipo.decode(), body=corpo)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for w, h in [(1280, 800), (390, 844), (768, 1024)]:
        page = browser.new_page(viewport={"width": w, "height": h})
        page.set_default_timeout(15000)
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        page.route(base + ("/**" if base == publico else "/api/**"), ler)
        page.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
        pagina = base + "/imovel/856c7f3d5d36bb09100821a5"
        page.goto(pagina)
        grupo = page.locator(".grupoPonto").filter(has_text="JSRE11")
        grupo.get_by_text("Torre Marble", exact=False).wait_for()
        assert "Torre Ebony" in grupo.inner_text()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=f"/tmp/ficha-{w}.png")
        grupo.scroll_into_view_if_needed()
        page.screenshot(path=f"/tmp/relacao-{w}.png")
        grupo.get_by_text("Comparar fundos", exact=False).click()
        page.get_by_role("table").wait_for()
        for ticker in ["AIEC11","JSRE11"]:
            assert ticker in page.locator(".gradeComparar").inner_text()
        page.go_back()
        grupo.get_by_text("Torre Ebony", exact=False).click()
        page.get_by_role("heading", name="Torre Ebony").wait_for()
        mesmo = page.locator(".grupoPonto").filter(has_text="Mesmo fundo")
        mesmo.get_by_text("Torre Marble", exact=False).wait_for()
        assert not mesmo.get_by_text("Comparar fundos", exact=False).count()
        assert page.locator(".detalhe section").evaluate("e=>e.scrollTop")==0
        if w==1280:
            page.route(base+"/api/v1/imoveis?**", lambda r:r.fulfill(status=503,json={}),times=1)
            page.goto(pagina)
            page.get_by_text("Tentar novamente",exact=True).click()
            grupo.wait_for()
            # Mesmo ponto exige igualdade exata, mesmo dentro da janela de busca.
            origem = dict(id=pagina.split("/")[-1],cnpj="35.765.826/0001-26",lat=-23.6229449,lon=-46.7012982)
            vizinho = {**origem, "id":"vizinho", "lat":origem["lat"]+0.00000001}
            page.route(base+"/api/v1/imoveis?**",lambda r:r.fulfill(json={"itens":[origem,vizinho],"mais":False}),times=1)
            page.reload()
            page.get_by_text("Nenhum outro registro",exact=False).wait_for()
            sem_ponto = {**origem, "lat":None, "lon":None, "referencia":"2026-09-30", "ticker":"AIEC11"}
            page.route(base+"/api/v1/imoveis/"+origem["id"],lambda r:r.fulfill(json=sem_ponto))
            page.reload()
            page.get_by_text("Sem coordenadas disponíveis",exact=True).wait_for()
            assert not page.locator(".geo,.mesmoPonto").count()
        assert not erros, erros
        print(w, "OK", flush=True)
        page.close()
    browser.close()
