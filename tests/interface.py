"""Teste público com Chromium local ou --staging. Não acessa o painel."""
import argparse
import json
import subprocess
from time import monotonic
from playwright.sync_api import sync_playwright
from urllib.parse import parse_qs, urlsplit

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--staging", action="store_true")
parser.add_argument("--curl", action="store_true", help="Usar TLS do sistema para ler a homologação")
parser.add_argument("--referencia", help="JSON salvo por etl/conferir_mapa.py --salvar")
args = parser.parse_args()
if args.curl and not args.staging:
    parser.error("--curl requer --staging")
base = "https://mapafiis.com" if args.staging else "http://localhost:8787"


def ler_publico(route):
    # O transporte alternativo não reproduz cookies, cache ou cabeçalhos de segurança.
    req = route.request
    assert req.method == "GET" and req.url.startswith(base + "/")
    inicio = monotonic()
    dados = subprocess.check_output([
        "curl", "-q", "-fsS", "--retry", "2", "-H", "Cache-Control: no-cache", "--max-time", "15", "-g", "-w",
        "\\n%{http_code} %{content_type}", req.url,
    ])
    if medindo:
        print(f"{w}px {urlsplit(req.url).path} {(monotonic()-inicio)*1000:.0f} ms", flush=True)
    corpo, info = dados.rsplit(b"\n", 1)
    status, tipo = info.decode().split(" ", 1)
    assert status == "200", status
    route.fulfill(status=200, content_type=tipo, body=corpo)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    for w,h in [(1280,780),(768,1024),(390,844)]:
        page=browser.new_page(viewport={'width':w,'height':h})
        page.set_default_timeout(20000 if args.staging else 7000)
        erros = []
        if args.curl:
            page.route(base + "/**", ler_publico)
        page.route("https://tile.openstreetmap.org/**",lambda route: route.abort())
        page.on("pageerror",lambda e:erros.append(str(e)))
        medindo = True
        abertura = monotonic()
        page.goto(base + "/")
        page.locator("article").first.wait_for()
        medindo = False
        print(f"{w}px até o primeiro registro {(monotonic()-abertura)*1000:.0f} ms", flush=True)
        page.screenshot(path=f"/tmp/fii-{w}.png")
        if w < 740:
            page.get_by_text("Ver mapa",exact=True).click()
        if args.referencia:
            with open(args.referencia, encoding="utf8") as arquivo:
                dados=json.load(arquivo)
            locais=len(set(map(tuple,dados.values())))
            esperado=f"{len(dados)} registros · {locais} locais"
            requisicoes=[]
            def registrar(req):
                if '/v1/pontos' in req.url or ('/v1/imoveis?' in req.url and 'localizados=1' in req.url):
                    requisicoes.append(req.url)
            page.on('request',registrar)
            todas=page.get_by_role('button',name='Todas as páginas')
            inicio=monotonic()
            todas.click()
            page.locator('.totalMapa span').get_by_text(esperado,exact=True).wait_for(timeout=48000)
            print(esperado,len(requisicoes),'consulta' if len(requisicoes)==1 else 'consultas',round(monotonic()-inicio,2),'s',flush=True)
            assert len(requisicoes)==1 and '/v1/pontos' in requisicoes[0]
            page.screenshot(path=f"/tmp/geral-{w}.png")
            marcador=page.locator('.pontoCvm[title$="neste ponto"]').first
            marcador.wait_for()
            n=int(marcador.locator('span').first.inner_text())
            marcador.press("Enter")
            dialogo=page.get_by_role("dialog")
            dialogo.locator("li").first.wait_for()
            assert dialogo.locator("li").count()==n
            assert len(requisicoes)==1+(n+29)//30
            for detalhe in requisicoes[1:]:
                params=parse_qs(urlsplit(detalhe).query)
                assert len(params["carga"][0])==64 and "bbox" in params
            page.keyboard.press("Escape")
            dialogo.wait_for(state="hidden")
            print(w, n, "registros do marcador conferidos",flush=True)
            todas.click()
        controle = page.get_by_role("navigation", name="Páginas do mapa")
        controle.get_by_role("button", name="Próxima página do mapa").click()
        controle.get_by_text("Página 2").wait_for()
        controle.get_by_role("button", name="Página anterior do mapa").click()
        controle.get_by_text("Página 1").wait_for()
        page.locator(".semMapa", has_text="Buscando").wait_for(state="hidden")
        page.locator(".leaflet-control-zoom-in").click()
        page.wait_for_url("**bbox=**")
        anterior = page.url
        page.locator(".semMapa",has_text="Buscando").wait_for(state="hidden")
        page.screenshot(path=f"/tmp/recorte-{w}.png")
        box=page.locator(".leaflet-container").bounding_box()
        x,y=box["x"]+box["width"]/2,box["y"]+box["height"]/2
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+70,y+40,steps=12)
        page.mouse.up()
        page.wait_for_url(lambda url: url!=anterior and 'bbox=' in url)
        assert len(parse_qs(urlsplit(page.url).query)["bbox"][0].split(","))==4
        page.get_by_text("Remover recorte",exact=True).click()
        page.wait_for_url(lambda url: 'bbox=' not in url)
        if w < 740:
            page.get_by_text("Ver lista",exact=True).click()
        page.get_by_role("button", name="Próxima", exact=True).click()
        page.locator("section").get_by_text("Página 2", exact=True).wait_for()
        page.locator("article").first.wait_for()
        busca = page.get_by_role("searchbox")
        busca.fill("ZZZZSEMRESULTADOMAPAFIIS")
        page.get_by_text("Nenhum resultado para estes filtros.", exact=True).wait_for()
        assert not page.locator("article").count()
        assert "pagina" not in parse_qs(urlsplit(page.url).query)
        # Falha única simulada no navegador, sem afetar o serviço real.
        page.route(base + "/api/v1/imoveis**",
                   lambda route: route.fulfill(status=503, json={}), times=1)
        busca.fill("HGLG11")
        page.get_by_role("button", name="Tentar novamente").click()
        page.locator("article").first.get_by_text("HGLG11",exact=False).wait_for()
        page.locator("article strong").first.click()
        page.get_by_text("Registro da CVM",exact=False).wait_for()
        page.go_back()
        assert page.get_by_role("searchbox").input_value()=="HGLG11"
        page.get_by_text("Fundos",exact=True).click()
        page.get_by_role("heading",name="Buscar fundos").wait_for()
        page.get_by_role("searchbox").fill("KNRI11")
        page.get_by_text("KNRI11",exact=True).click()
        page.get_by_text("12.005.956/0001-65",exact=True).wait_for()
        page.get_by_role("table").wait_for()
        linhas=page.locator(".serie-fii tbody tr")
        assert linhas.count()==12
        periodo=page.get_by_label("Período do histórico")
        periodo.select_option("4")
        page.get_by_label("Indicador histórico").select_option("area")
        assert linhas.count()==4
        assert "m²" in page.locator(".resumoSerie").inner_text()
        page.locator(".serie .recharts-surface").first.wait_for()
        page.locator(".serie").screenshot(path=f"/tmp/evolucao-{w}.png")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        periodo.select_option("0")
        assert linhas.count()>12
        page.get_by_label("Indicador histórico").select_option("registros")
        assert "m²" not in page.locator(".resumoSerie").inner_text()
        page.get_by_role("table").scroll_into_view_if_needed()
        page.screenshot(path=f"/tmp/serie-{w}.png")
        page.get_by_role("searchbox").fill("Botafogo")
        page.locator(".ativos a").first.click()
        page.get_by_text("Fundo declarante",exact=True).wait_for()
        page.get_by_role("button",name="Voltar",exact=False).click()
        page.locator(".ativos a").first.wait_for()
        assert page.get_by_role("searchbox").input_value()=="Botafogo"
        page.get_by_role("button",name="Voltar",exact=False).click()
        page.get_by_text("KNRI11",exact=True).wait_for()
        assert page.get_by_role("searchbox").input_value()=="KNRI11"
        page.goto(base + "/?localizados=1")
        page.locator("article footer button").first.click()
        page.locator(".ficha").get_by_text("Ver imóvel",exact=False).wait_for()
        assert "bbox" not in page.url
        page.locator(".fecharFicha").click()
        if w < 740:
            page.get_by_text("Ver lista",exact=True).click()
        assert page.get_by_role("button",name="Com localização").get_attribute("aria-pressed")=="true"
        assert not erros, erros
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        print(w,"OK")
        page.close()
    browser.close()
