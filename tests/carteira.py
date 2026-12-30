"""Testes no build local ou em homologação, com a API pública da V2."""
from urllib.parse import unquote, urlsplit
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


def simular_pontos(route):
    cnpj = unquote(urlsplit(route.request.url).path.split("/")[-1])
    knri = cnpj.startswith("12.005.956")
    ticker = "KNRI11" if knri else "AIEC11"
    route.fulfill(json=dict(cnpj=cnpj, ticker=ticker, nome=ticker, segmento="Teste",
                            referencia="2026-09-30", carteira=[
        dict(id=str(i), descricao="Teste", endereco="Rua", tipo="Sala",
             area_m2=10, lat=-23, lon=lon)
        for i, lon in enumerate([-46, -47 if knri else -48])
    ]))


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for w, h in [(1280, 800), (390, 844), (768, 1024)]:
        page = browser.new_page(viewport={"width": w, "height": h})
        page.set_default_timeout(15000)
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        page.route(base + ("/**" if base == publico else "/api/**"), ler)
        page.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
        page.goto(base + "/carteira")
        page.get_by_text("Adicione seu primeiro fundo", exact=True).wait_for()
        for ticker, valor in [("KNRI11", "1.250,50"), ("AIEC11", "749,50")]:
            page.get_by_role("button", name="+ Adicionar fundo").click()
            page.get_by_label("Buscar fundo").fill(ticker)
            page.locator(".sugestoes button", has_text=ticker).first.click()
            entrada = page.get_by_label("Valor da posição")
            entrada.fill("-10")
            page.get_by_text("Salvar posição").click()
            page.get_by_role("alert").wait_for()
            entrada.fill(valor)
            page.get_by_text("Salvar posição").click()
            page.get_by_label("Editar " + ticker).wait_for()
        assert "2.000,00" in page.locator(".numeros").inner_text()
        assert "1,88" in page.locator(".numeros").inner_text()
        assert page.locator(".faixa").count() == 2
        page.reload()
        page.get_by_label("Editar AIEC11").wait_for()
        page.get_by_label("Editar KNRI11").wait_for()
        page.locator(".pontoCvm").first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=f"/tmp/carteira{w}.png")
        page.get_by_label("Filtrar imóveis por fundo").select_option(label="KNRI11")
        page.get_by_label("Buscar imóveis").fill("Botafogo")
        page.get_by_text("Nenhum registro com coordenadas",exact=False).wait_for()
        assert page.locator(".ativos a").count() == 1
        page.get_by_label("Editar KNRI11").click()
        page.get_by_label("Valor da posição").fill("749.50")
        page.get_by_text("Salvar posição").click()
        page.locator(".faixa b").first.get_by_text("50%",exact=True).wait_for()
        page.route(base+"/api/v1/fundos/12.005.956**",lambda r:r.fulfill(status=503,json={}),times=1)
        page.reload()
        page.get_by_text("Há informes indisponíveis",exact=False).wait_for()
        assert "1.499,00" in page.locator(".numeros").inner_text()
        assert page.locator(".numeros dd").last.inner_text() == "2"
        page.get_by_text("Tentar novamente").click()
        page.get_by_label("Editar KNRI11").wait_for()
        page.route(base+"/api/v1/fundos/**", simular_pontos)
        page.reload()
        page.get_by_label("Só pontos com vários fundos (1)").check()
        assert page.locator(".ativos a").count() == 2
        assert "4 de 4 registros" in page.locator(".cobertura").inner_text()
        page.get_by_text("Limpar filtros da carteira").click()
        assert page.locator(".ativos a").count() == 4
        for ticker in ["AIEC11","KNRI11"]:
            page.get_by_label("Editar "+ticker).click()
            page.get_by_text("Remover",exact=True).click()
            page.get_by_text("Confirmar remoção").click()
        page.get_by_text("Adicione seu primeiro fundo", exact=True).wait_for()
        assert not erros, erros
        print(w,"OK",flush=True)
        page.close()
    browser.close()
