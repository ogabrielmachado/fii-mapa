"""Simula o Access e restauração do histórico sem tocar na conta real."""
import subprocess
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

with TemporaryDirectory() as pasta:
    modulo = pasta + "/saida.cjs"
    subprocess.run(["worker/node_modules/.bin/esbuild", "worker/src/saida.ts",
                    "--bundle", "--platform=node", "--outfile="+modulo], check=True)
    pagina = subprocess.check_output(["node", "-e", """
    const {protegerHistorico}=require(process.argv[1])
    protegerHistorico(new Response('<head></head><body>Privado<a href="/cdn-cgi/access/logout">Sair</a></body>'),'teste')
      .then(r=>r.text()).then(console.log)
    """, modulo], text=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"],
                                 ignore_default_args=["--disable-back-forward-cache"])
    for modo in ('normal', 'sem_canal', 'sem_storage'):
        contexto = browser.new_context()
        if modo == 'sem_canal':
            contexto.add_init_script('window.BroadcastChannel = undefined')
        elif modo == 'sem_storage':
            contexto.add_init_script("Storage.prototype.removeItem = Storage.prototype.setItem = () => { throw Error('bloqueado') }")
        acessos = []

        def simular(route):
            req = route.request
            assert req.method == "GET"
            acessos.append(req.url)
            if req.url.endswith('/logout'):
                body = "Saiu"
            else:
                body = "Login" if any(u.endswith('/logout') for u in acessos) else pagina
            route.fulfill(content_type="text/html", body=body,
                          headers={"Content-Security-Policy": "script-src 'nonce-teste'", "Cache-Control": "private, no-store"})

        contexto.route("https://teste.invalid/**", simular)
        a, b = contexto.new_page(), contexto.new_page()
        url = "https://teste.invalid/admin?pagina=2"
        for aba in (a, b):
            aba.goto(url)
        if modo != "sem_storage":
            a.evaluate("localStorage.setItem('carteira','ok')")
        a.get_by_text("Sair").click()
        a.get_by_text("Saiu").wait_for()
        b.get_by_text("Acessar o painel novamente").wait_for()
        assert "Privado" not in b.locator("body").inner_text()
        a.go_back()
        a.get_by_text("Login").wait_for()
        b.evaluate("dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}))")
        b.get_by_text("Login").wait_for()
        assert acessos.count(url) == 4
        if modo != "sem_storage":
            assert a.evaluate("localStorage.getItem('carteira')") == "ok"
        contexto.close()
        print(modo, 'OK')
    # Mesmo sem sincronização ou navegação, descartar a visualização local.
    contexto = browser.new_context()
    acessos = []
    contexto.route("https://teste.invalid/**", simular)
    contexto.add_init_script("""
        window.BroadcastChannel = undefined
        Storage.prototype.setItem = () => { throw Error('bloqueado') }
        document.addEventListener('click', e => e.preventDefault())
    """)
    a = contexto.new_page()
    a.goto(url)
    a.get_by_text("Sair").click()
    a.get_by_text("Acessar o painel novamente").wait_for()
    assert "Privado" not in a.locator("body").inner_text()
    assert acessos == [url]
    print("descarte local OK")
    browser.close()
