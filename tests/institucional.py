"""Páginas informativas do build de homologação, sem acesso à API ou a terceiros."""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

base = "http://localhost:8787"
externos = []

def atender(route):
    url = route.request.url
    path = urlsplit(url).path
    if url.startswith(base+"/") and route.request.resource_type == "document":
        return route.fulfill(path="frontend/dist-staging/index.html")
    if url in (base+"/favicon.svg", base+"/favicon.ico", base+"/apple-touch-icon.png"):
        return route.fulfill(path="frontend/dist-staging"+path)
    if url.startswith(base+"/assets/") and ".." not in path:
        return route.fulfill(path="frontend/dist-staging"+path)
    externos.append(path)
    route.abort()

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox"])
    for w in (320, 390, 841, 1001, 1280):
        page = browser.new_page(viewport=dict(width=w,height=820))
        page.set_default_timeout(8000)
        page.route("**/*", atender)
        page.goto(base+"/sobre?teste=privado")
        menu=page.get_by_role("navigation",name="Institucional")
        descricoes=set()
        for rota in ("sobre","metodologia","privacidade","termos","contato"):
            if rota!="sobre":
                menu.locator(f'a[href="/{rota}"]').click()
            expect(page.locator('head link[rel="canonical"]')).to_have_attribute("href","https://mapafiis.com/"+rota)
            expect(page.locator('head meta[name="robots"]')).to_have_attribute("content","noindex, nofollow")
            if rota == "privacidade":
                expect(page.get_by_text("A publicidade está desativada.", exact=False)).to_be_visible()
                expect(page.locator(".preferenciaAds, ins.adsbygoogle")).to_have_count(0)
            titulo=page.locator("h1").inner_text()
            expect(page).to_have_title(titulo+" · Mapa FIIs")
            desc=page.locator('head meta[name="description"]').get_attribute("content")
            assert desc and "privado" not in desc
            descricoes.add(desc)
            assert page.evaluate("""[document.documentElement,document.querySelector('header'),
                document.querySelector('.pagina')].every(e=>e.scrollWidth<=e.clientWidth)"""), (w,rota)
            if rota in ("privacidade","contato"):
                expect(page.locator('a[href="mailto:contato@mapafiis.com"]')).to_be_visible()
            if rota=="sobre":
                page.screenshot(path=f"/tmp/sobre-{w}.png")
        assert len(descricoes)==5
        page.reload()
        page.locator("h1").wait_for()
        page.locator("header").get_by_text("Sobre",exact=True).click()
        expect(page.locator("h1")).to_have_text("Sobre o Mapa FIIs")
        page.close()
        print(w,"OK")
    assert not externos, externos
    page=browser.new_page()
    page.route("**/*",atender)
    fundo=dict(cnpj="00.000.001/0001-00",ticker="ABCD11",nome="Fundo Exemplo",carteira=[],
               historico=[],total_imoveis=0,total_tipos=0,area_total=0,referencia="2026-09-30")
    imovel=dict(fundo,id="a"*24,nome="Edifício Central",fundo=fundo["nome"],area=None)
    page.route(base+"/api/v1/imoveis/**",lambda r:r.fulfill(json=imovel))
    page.route(base+"/api/v1/fundos/**",lambda r:r.fulfill(json=fundo))
    page.goto(base+"/imovel/"+imovel["id"]+"?q=privado")
    canonical=page.locator('head link[rel="canonical"]')
    expect(canonical).to_have_attribute("href","https://mapafiis.com/imovel/"+imovel["id"])
    expect(page).to_have_title("Edifício Central · ABCD11 · Mapa FIIs")
    page.locator(".declarante").click()
    expect(page).to_have_title("ABCD11 · Fundo Exemplo · Mapa FIIs")
    expect(canonical).to_have_attribute("href","https://mapafiis.com/fundo/ABCD11")
    page.get_by_role("navigation",name="Principal").get_by_text("Salvos",exact=True).click()
    expect(canonical).to_have_count(0)
    print("Fichas OK")
    browser.close()
