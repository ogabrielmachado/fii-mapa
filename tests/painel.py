"""Validação local do painel com dados simulados e sem sessão administrativa."""
import subprocess
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

with TemporaryDirectory() as pasta:
    modulo = pasta + "/painel.cjs"
    subprocess.run(["worker/node_modules/.bin/esbuild", "worker/src/admin.ts",
                    "--bundle", "--platform=node", "--outfile="+modulo], check=True)
    pagina = subprocess.check_output(["node", "-e", """
    const {painel,status}=require(process.argv[1])
    const dados={publicado:'2026-12-28 12:00:00',fundos:1530,com_ativos:706,registros:6016,
      enderecos:4262,invalidos:268,compartilhados:56,repeticoes:220,sem_area:26,historico:25790,
      top3_pct:96.244,periodos_sem_imoveis:11292,localizados:436,pendentes:3800,falhas:0}
    status({fetch:async url=>Response.json(url.endsWith('/reservas')?{reservas:375,rotinas:{geo:Date.UTC(2025,11,29,22,55)/1000,backup:Date.UTC(2025,11,29,14,35)/1000,proximoGeo:Date.UTC(2030,11,30,8,30)/1000,proximoBackup:Date.UTC(2030,11,30,8,0)/1000}}:dados)})
      .then(painel).then(html=>console.log(String(html)))
    """, modulo], text=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for w, h in [(1280,800),(768,1024),(390,844),(320,640)]:
        page = browser.new_page(viewport={"width":w,"height":h})
        page.route("**/*",lambda r:r.abort())
        page.set_content(pagina)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.get_by_role("progressbar").count()==3
        assert "1.125 reservas disponíveis" in page.locator("#geo").inner_text()
        assert "até 100 consultas" in page.locator("#geo").inner_text()
        assert "99,57%" in page.locator("#qualidade").inner_text()
        assert "96,244%" in page.locator("#cvm").inner_text()
        assert page.locator(".atalhos a").count()==4
        agenda = page.locator(".rotinas")
        assert agenda.locator("time").count() == 4
        assert "19:55" in agenda.inner_text() and "05:00:00" in agenda.inner_text()
        assert "05:30:00" in agenda.inner_text() and agenda.inner_text().count("Pendente") == 2
        agenda.screenshot(path=f"/tmp/agenda-{w}.png")
        page.screenshot(path=f"/tmp/painel-{w}.png",full_page=True)
        assert page.locator("nav svg").count()==5
        link=page.get_by_role("link", name="Geoapify",exact=True)
        link.focus()
        page.keyboard.press("Enter")
        page.locator("#geo:target").wait_for()
        assert link.bounding_box()["height"] >= 44
        page.close()
        print(w,"OK")
    browser.close()
