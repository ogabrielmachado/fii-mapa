"""Formulário real com origem de leitura e mosaicos simulados. Sem gravação."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

base = "https://example.org"
url = base + "/admin/enderecos/" + "a"*24
politica = ("default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'; style-src-elem 'self' 'unsafe-inline'; "
            "script-src 'nonce-dGVzdGU='; img-src https://tile.openstreetmap.org")
with TemporaryDirectory() as pasta:
    modulo = str(Path(pasta) / "review.cjs")
    subprocess.run(["worker/node_modules/.bin/esbuild", "worker/src/review.ts",
                    "--bundle", "--platform=node", "--outfile="+modulo], check=True)
    pagina = subprocess.check_output(["node", "-e", """
    const {detail}=require(process.argv[1])
    const item={chave:'Rua das Flores, 123',fundo:'Fundo exemplo',nome:'Edifício Jardim',
      endereco:'Rua das Flores, 123',carga:'exemplo',lat:null,lon:null}
    async function render(){
      const par=await crypto.subtle.generateKey({name:'Ed25519'},true,['sign','verify'])
      const env={REVISAO_PKCS8:Buffer.from(await crypto.subtle.exportKey('pkcs8',par.privateKey)).toString('base64'),
        OCI_HISTORICO:{fetch:async()=>Response.json({results:[item,{...item,fundo:'Outro fundo'}],
          log:[{id:2,lat:-22,lon:-45,criado:'2026-01-01',motivo:'Simulação'}]})}}
      console.log(String(await detail(env,'a'.repeat(24),undefined,'dGVzdGU=')))
    }
    render()
    """, modulo])

mosaico = """<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256">
<rect width="256" height="256" fill="#e5edef"/>
<path d="M0 128H256 M128 0V256 M0 0L256 256" stroke="white" stroke-width="8"/>
<text x="24" y="100" fill="#567">Mapa simulado</text></svg>"""


def servir(route):
    pedido = route.request
    if pedido.method != "GET":
        envios.append(pedido.method)
        return route.abort()
    if pedido.url == url:
        return route.fulfill(body=pagina, content_type="text/html", headers={
            "Content-Security-Policy": politica, "Referrer-Policy": "no-referrer"})
    if pedido.url.startswith(base + "/assets/revisao-v1."):
        return route.fulfill(path="frontend/dist-staging"+pedido.url[len(base):])
    if pedido.url.startswith("https://tile.openstreetmap.org/"):
        referencias.append(pedido.headers.get("referer"))
        if falha:
            return route.abort()
        return route.fulfill(body=mosaico, content_type="image/svg+xml")
    return route.abort()


with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for largura in (1280, 768, 390):
        p = b.new_page(viewport={"width": largura, "height": 920})
        p.set_default_timeout(6000)
        envios, referencias, erros = [], [], []
        falha = False
        p.on("pageerror", lambda e: erros.append(str(e)))
        p.route("**/*", servir)
        p.goto(url)
        marca = p.locator("header a.marca")
        assert marca.get_attribute("href") == "/admin" and marca.inner_text().strip() == "Mapa FIIs"
        assert marca.locator("svg").is_visible() and "Painel" not in p.locator("header").inner_text()
        p.locator("header").screenshot(path=f"/tmp/topo-{largura}.png")
        assert not referencias
        # Interceptar a confirmação final antes de qualquer envio.
        p.evaluate("""() => {
          window.acoes=[]
          document.addEventListener('submit', e=>{
            if(!e.defaultPrevented) window.acoes.push(new FormData(e.target,e.submitter).get('acao'))
            e.preventDefault()
          })
        }""")
        salvar = p.get_by_role("button",name="Salvar coordenadas")
        dialogo = p.get_by_role("dialog")
        p.locator("[name=motivo]").fill("Documento de teste <CVM>")
        p.locator("[name=confirmar]").check()
        salvar.click()
        assert not dialogo.is_visible()
        p.locator("[name=lat]").fill("−23,55")
        p.locator("[name=lon]").fill("-46,63")
        p.locator("[name=confirmar]").check()
        salvar.click()
        assert "todos os 2 registros" in dialogo.inner_text()
        assert "-23.55, -46.63" in dialogo.inner_text()
        assert "<CVM>" in dialogo.inner_text()
        p.screenshot(path=f"/tmp/conferencia-{largura}.png")
        p.get_by_text("Voltar à edição").click()
        assert p.evaluate("window.acoes")==[]
        salvar.click()
        p.get_by_text("Confirmar coordenadas",exact=True).click()
        p.get_by_text("Voltar ao dado automático",exact=True).click()
        assert "pode ficar sem coordenadas" in dialogo.inner_text()
        p.keyboard.press("Escape")
        assert p.evaluate("window.acoes")==["salvar"]
        p.get_by_text("Voltar ao dado automático",exact=True).click()
        p.get_by_text("Confirmar retorno ao automático",exact=True).click()
        assert p.evaluate("window.acoes")==["salvar","restaurar"]
        p.reload()
        p.locator("#abrirMapa").click()
        p.locator("#marcarCentro").click()
        usar = p.locator("#usarPonto")
        assert usar.is_disabled()
        lat, lon = p.locator("[name=lat]"), p.locator("[name=lon]")
        lat.fill("−23,55")
        lon.fill("-46,63")
        p.locator("#centralizar").click()
        p.wait_for_function("""() => {
          const tiles=[...document.querySelectorAll('.leaflet-tile')]
          return tiles.length && tiles.every(t=>t.naturalWidth)
        }""")
        p.locator("[name=confirmar]").check()
        p.locator("#mapaRevisao").click(position={"x": 116, "y": 170})
        assert lat.input_value() == "−23,55" and usar.is_enabled()
        assert not lat.evaluate("e=>e.validity.valid")
        p.locator("#cancelarPrevia").click()
        assert lat.evaluate("e=>e.validity.valid")
        p.locator("#marcarCentro").press("Enter")
        usar.click()
        assert abs(float(lat.input_value())+23.55)<0.00001
        assert not p.locator("[name=confirmar]").is_checked()
        assert not p.locator("form").evaluate("e=>e.checkValidity()")
        p.locator("#mapaRevisao").evaluate("e=>e.scrollIntoView({block:'center'})")
        p.screenshot(path=f"/tmp/revisao-{largura}.png")
        p.locator("#desfazerPonto").click()
        assert not lat.input_value() and not lon.input_value()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert referencias and set(referencias)<={None, base+"/"}
        falha = True
        p.reload()
        lat.fill("-23.55")
        lon.fill("-46.63")
        p.locator("#abrirMapa").click()
        p.locator("#erroMosaico").wait_for()
        p.locator("#marcarCentro").click()
        assert usar.is_disabled() and lat.input_value()=="-23.55"
        assert not envios and not erros, (envios, erros)
        p.close()
        print(largura, "OK")
    b.close()
