"""Navegação por teclado no build local de homologação com API simulada."""
from playwright.sync_api import sync_playwright, expect

base = "http://localhost:8787"
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for largura in (320,390,740,768,841,1001,1280):
        p = b.new_page(viewport={"width":largura,"height":840})
        p.set_default_timeout(6000)
        p.route(base+"/api/**", lambda r:r.fulfill(json={"itens":[],"mais":False} if "imoveis" in r.request.url else []))
        p.route("https://tile.openstreetmap.org/**",lambda r:r.abort())
        mapas = []
        p.on("request",lambda r:mapas.append(r.url) if "/assets/Mapa-" in r.url else None)
        p.goto(base+"/")
        p.get_by_text("Nenhum resultado para estes filtros.",exact=True).wait_for()
        p.keyboard.press("Tab")
        assert p.locator(".pular").evaluate("e=>e===document.activeElement")
        p.screenshot(path=f"/tmp/teclado-{largura}.png")
        p.keyboard.press("Enter")
        p.keyboard.press("Tab")
        assert p.get_by_role("searchbox").evaluate("e=>e===document.activeElement")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if largura<=740:
            assert not mapas and not p.locator(".leaflet-container").count()
            for _ in range(5):
                p.keyboard.press("Tab")
            assert p.locator(".alternar").evaluate("e=>e===document.activeElement")
            p.keyboard.press("Enter")
        p.locator(".leaflet-container").wait_for()
        assert mapas
        p.get_by_text("Comparar",exact=True).click()
        p.get_by_role("heading",name="Comparar fundos").wait_for()
        p.wait_for_function("document.activeElement.id==='principal'")
        assert p.title()=="Comparar fundos · Mapa FIIs"
        menu=p.get_by_role("navigation",name="Principal")
        links=menu.get_by_role("link")
        assert links.count()==5
        assert links.evaluate_all("links=>links.every(a=>a.offsetHeight>=44 && a.offsetWidth>=44 && a.scrollWidth<=a.clientWidth)")
        for nome in ["Fundos","Minha carteira","Salvos","Explorar"]:
            menu.get_by_role("link",name=nome,exact=True).click()
            expect(menu.locator('[aria-current="page"]')).to_have_text(nome)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if nome=="Fundos" and largura<=740:
                assert p.get_by_label("Segmento nos resultados").bounding_box()["width"]>230
            if largura in (320,390,1280):
                p.screenshot(path=f"/tmp/nav-{nome}-{largura}.png")
        p.close()
        print(largura,"OK")
    b.close()
