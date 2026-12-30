"""Teste de metadados reais no Chromium, sem usar chaves ou serviços externos."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

class Site(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def metadados(self):
        h=self.headers
        return (h.get('Sec-Fetch-Mode')=='same-origin' and h.get('Sec-Fetch-Site')=='same-origin'
                and h.get('Sec-Fetch-Dest')=='empty' and h.get('X-Mapa-Fiis')=='v2')

    def do_POST(self):
        global desafios,ativo
        if (self.path!='/api/sessao' or not self.metadados() or
            self.headers.get('Origin')!=site or self.headers.get('X-Turnstile-Token')!='simulado'):
            return self.send_error(403)
        desafios+=1
        ativo=True
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        caminho=self.path.split('?')[0]
        if caminho.startswith('/api/'):
            if not self.metadados():
                return self.send_error(403)
            if not ativo:
                return self.send_error(401)
            tipo='application/json'
            body=b'[]' if caminho.endswith('tipos') else b'{"itens":[],"mais":false}'
        elif caminho=='/':
            tipo='text/html'
            body=Path('frontend/dist-staging/index.html').read_bytes()
        elif caminho.startswith('/assets/') and '..' not in caminho:
            tipo='text/css' if caminho.endswith('.css') else 'text/javascript'
            body=Path('frontend/dist-staging'+caminho).read_bytes()
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',tipo)
        self.end_headers()
        self.wfile.write(body)

servidor=ThreadingHTTPServer(('127.0.0.1',0),Site)
site='http://127.0.0.1:'+str(servidor.server_port)
Thread(target=servidor.serve_forever,daemon=True).start()

def atender(route):
    if route.request.url.startswith(site+'/'):
        return route.continue_()
    if route.request.url.startswith('https://challenges.cloudflare.com/'):
        return route.fulfill(content_type='text/javascript', body="""
        window.turnstile={render(el,opts){
            const b=document.createElement('button')
            b.textContent='Confirmar teste'
            b.onclick=()=>opts.callback('simulado')
            el.append(b)
            return 'teste'
        },remove(){}}
        """)
    route.abort()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    for w in (320,1280):
        desafios,ativo=0,False
        page=browser.new_page(viewport={'width':w,'height':780})
        page.set_default_timeout(6000)
        page.route('**/*',atender)
        page.goto(site+'/')
        confirmar=page.get_by_role('button',name='Confirmar teste')
        confirmar.wait_for()
        page.screenshot(path=f'/tmp/desafio-{w}.png')
        assert page.locator('dialog').count()==1
        confirmar.click()
        page.get_by_text('Nenhum resultado para estes filtros.').wait_for()
        assert desafios==1
        ativo=False
        page.get_by_role('searchbox').fill('Centro')
        confirmar.click()
        page.get_by_text('Nenhum resultado para estes filtros.').wait_for()
        assert desafios==2
        page.close()
        print(w,'OK')
    browser.close()
