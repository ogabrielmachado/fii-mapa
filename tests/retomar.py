"""Navegação local da fila com dados simulados, sem gravação."""
import json
import subprocess
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

base = "https://example.org/admin/enderecos"
url = base + "?q=Jardim&filtro=Todos&pagina=2"
with TemporaryDirectory() as pasta:
    modulo = pasta + "/review.cjs"
    subprocess.run(["worker/node_modules/.bin/esbuild", "worker/src/review.ts",
                    "--bundle", "--platform=node", "--outfile="+modulo], check=True)
    lista, ficha, retorno, incerto = json.loads(subprocess.check_output(["node", "-e", """
    const {queue,detail,responderRevisao}=require(process.argv[1])
    async function render(){
      const par=await crypto.subtle.generateKey({name:'Ed25519'},true,['sign','verify'])
      const itens=Array.from({length:14},(_,i)=>({id:i.toString(16).padStart(24,'0'),
        chave:'Rua Jardim, '+(100+i),total:i%3+1,lat:null,lon:null}))
      const env={REVISAO_PKCS8:Buffer.from(await crypto.subtle.exportKey('pkcs8',par.privateKey)).toString('base64'),
        OCI_HISTORICO:{fetch:async(_,req)=>Response.json(JSON.parse(req.body).rota==='fila'?itens:{results:[itens[7]],log:[]})}}
      const url=new URL(process.argv[2])
      const lista=await queue(env,url)
      const ficha=await detail(env,itens[7].id,url)
      url.searchParams.set('retorno',itens[7].id)
      const body=new URLSearchParams({lat:'-23',lon:'-46',acao:'salvar',motivo:'Conferido',versao:'0',confirmar:'sim'})
      const req=new Request(url,{method:'POST',body,headers:{origin:url.origin,'content-length':String(body.toString().length)}})
      const retorno=await queue(env,url)
      env.OCI_HISTORICO.fetch=async()=>{throw Error('Conexão interrompida')}
      const resp=await responderRevisao(env,itens[7].id,'teste',req)
      console.log(JSON.stringify([lista,ficha,retorno,await resp.text()].map(String)))
    }
    render()
    """, modulo, url]))

def servir(route):
    req = route.request
    assert req.method == "GET"
    corpo = incerto if req.url==base+"/simulacao" else ficha if req.url.startswith(base+"/") else retorno if "retorno=" in req.url else lista
    route.fulfill(content_type="text/html; charset=utf-8", body=corpo)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for w in [1280,768,390,320]:
        page = browser.new_page(viewport={"width":w,"height":800})
        page.set_default_timeout(5000)
        page.route("**/*", servir)
        page.goto(url)
        page.get_by_text("Rua Jardim, 107",exact=True).click()
        page.get_by_text("← Endereços").click()
        page.wait_for_url("**#retomada")
        assert url+"&retorno=" in page.url
        assert page.locator("#retomada").bounding_box()["y"] < 100
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=f"/tmp/retomar-{w}.png")
        page.get_by_text("Ir ao endereço seguinte",exact=False).click()
        assert "Rua Jardim, 108" in page.locator("article:target").inner_text()
        page.get_by_text("Limpar filtros").click()
        assert page.url==base
        page.goto(base+"/simulacao")
        page.get_by_role("heading",name="Gravação sem confirmação").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=f"/tmp/incerto-{w}.png")
        page.get_by_text("Consultar histórico").click()
        page.wait_for_url("**#historico")
        assert page.locator("#historico").is_visible()
        page.go_back()
        page.get_by_text("Voltar à fila").click()
        page.wait_for_url("**#retomada")
        assert url+"&retorno=" in page.url
        page.close()
        print(w,"OK")
    browser.close()
