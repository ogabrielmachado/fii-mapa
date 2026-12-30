"""Regressão visual local com fundos fictícios e favorito de uma versão anterior."""
from urllib.parse import unquote, urlencode, urlsplit
from playwright.sync_api import sync_playwright

base = "http://localhost"
fundos = [dict(cnpj=f"00.000.00{i}/0001-00", ticker=ticker, nome=nome,
               segmento=segmento, referencia="2026-09-30", bolsa="Sim",
               total_imoveis=1, total_tipos=1, area_total=2000,
               carteira=[dict(tipo="Edifício", id=str(i).zfill(24), descricao="Edifício "+ticker,
                              endereco="Rua das Flores, 100", lat=-23+i, lon=-46+i)])
          for i, (ticker, nome, segmento) in enumerate([
              ("ABCD11", "Fundo Imobiliário Centro Empresarial", "Escritórios"),
              ("EFGH11", "Fundo Logístico Industrial", "Logística"),
              ("IJKL11", "Fundo de Investimento Imobiliário em Centros Comerciais", "Shoppings"),
              ("MNOP11", "Fundo Imobiliário Residencial", "Residencial")])]


def atender(route):
    path = unquote(urlsplit(route.request.url).path)
    if path == "/api/v1/fundos":
        return route.fulfill(json=fundos)
    if path.startswith("/api/v1/fundos/"):
        return route.fulfill(json=next(f for f in fundos if path.endswith(f["cnpj"])))
    if path.startswith("/assets/") and ".." not in path:
        return route.fulfill(path="frontend/dist-staging"+path)
    if route.request.resource_type == "document":
        return route.fulfill(path="frontend/dist-staging/index.html")
    route.abort()


def conferir(page, nome, largura):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=f"/tmp/{nome}-{largura}.png")


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for w in (320, 390, 768, 1280):
        page = browser.new_page(viewport={"width": w, "height": 850})
        page.set_default_timeout(5000)
        page.route("**/*", atender)
        page.goto(base+"/fundos")
        page.locator(".linhaFundo .rotuloSegmento").nth(3).wait_for()
        conferir(page, "catalogo", w)
        page.evaluate("""localStorage.setItem('mapafiis:v2:salvos',JSON.stringify([{
          tipo:'imovel',id:'a'.repeat(24),nome:'Edifício Central',legenda:'Centro',referencia:'2026-09-30'
        }]))""")
        page.reload()
        page.get_by_title("Salvar · ABCD11").click()
        page.get_by_text("Salvos", exact=True).click()
        page.reload()
        page.locator(".resumoSalvo .torres").wait_for()
        page.locator(".resumoSalvo .cidade").wait_for()
        conferir(page, "favoritos", w)
        page.goto(base+"/comparar?"+urlencode([("f",f["cnpj"]) for f in fundos[:3]]))
        page.locator(".colunaFundo .rotuloSegmento").nth(2).wait_for()
        conferir(page, "comparacao", w)
        page.evaluate("p => localStorage.setItem('mapafiis:v2:carteira',JSON.stringify(p))",
                      [dict(cnpj=f["cnpj"], centavos=v) for f, v in zip(fundos, [500000,300000,200000])])
        page.goto(base+"/carteira")
        page.locator(".posicao .lojas").wait_for()
        page.get_by_role("button", name="Aproximar mapa").wait_for()
        assert page.locator(".posicao .segmento").count() == 3
        assert page.locator(".leaflet-control-zoom-in").bounding_box()["width"] >= 44
        assert page.locator(".leaflet-control-zoom-out").bounding_box()["height"] >= 44
        page.get_by_role("button", name="Recarregar fundo do mapa").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator(".avisoBase").evaluate("""el => {
            const aviso=el.getBoundingClientRect()
            return [...document.querySelectorAll(".pontoCvm")].every(p=>{
                const r=p.getBoundingClientRect()
                return aviso.bottom <= r.top || aviso.left >= r.right || aviso.right <= r.left
            })
        }""")
        assert page.locator(".pagina").evaluate("el => el.scrollWidth <= el.clientWidth")
        page.add_style_tag(content="html,body,#root,.atlas{height:auto;overflow:visible}")
        page.screenshot(path=f"/tmp/posicoes-{w}.png",full_page=True)
        page.close()
        print(w, "OK")
    browser.close()
