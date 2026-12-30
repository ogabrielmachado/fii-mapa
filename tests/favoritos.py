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
        page.goto(base + "/?localizados=1")
        page.locator("article .marcar").first.click()
        page.get_by_text("Fundos", exact=True).click()
        page.get_by_role("searchbox").fill("KNRI11")
        page.get_by_title("Salvar · KNRI11").click()
        page.get_by_text("Salvos", exact=True).click()
        page.reload()
        page.locator(".favoritos .bloco").nth(1).wait_for()
        page.screenshot(path=f"/tmp/salvos{w}.png")
        page.get_by_text("Comparar →").click()
        page.locator(".colunaFundo progress").wait_for()
        busca = page.get_by_role("searchbox")
        busca.fill("KNRI11")
        assert page.locator(".sugestoes button").first.is_disabled()
        for ticker in ["HGLG11", "AIEC11"]:
            busca.fill(ticker)
            page.locator(".sugestoes button", has_text=ticker).first.click()
        page.locator(".colunaFundo progress").nth(2).wait_for()
        assert not busca.count()
        tabela = page.get_by_role("table", name="Registros por tipo de imóvel")
        assert tabela.locator("thead th").count() == 4
        assert "%" in tabela.inner_text()
        tabela.scroll_into_view_if_needed()
        page.screenshot(path=f"/tmp/tipos{w}.png")
        page.evaluate("window.scrollTo(0,0)")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=f"/tmp/comparar{w}.png")
        page.reload()
        page.locator(".colunaFundo progress").nth(2).wait_for()
        page.get_by_label("Retirar HGLG11").click()
        page.get_by_label("Retirar HGLG11").wait_for(state="detached")
        assert "HGLG11" not in page.locator(".gradeComparar").inner_text()
        tabela.wait_for()
        assert tabela.locator("thead th").count() == 3
        assert "HGLG11" not in tabela.inner_text()
        page.get_by_text("Salvos", exact=True).click()
        page.get_by_title("Remover dos salvos · KNRI11").click()
        page.reload()
        page.get_by_text("Todos (1)", exact=True).wait_for()
        assert not erros, erros
        print(w, "OK", flush=True)
        page.close()
    browser.close()
