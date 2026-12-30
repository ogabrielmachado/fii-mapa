"""Teste isolado com IDs fictícios e carregador local."""
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import os
import subprocess
from playwright.sync_api import sync_playwright, expect

base = 'http://localhost'
pedidos = []
def atender(route):
    url = route.request.url
    path = urlsplit(url).path
    if url.startswith('https://pagead2.googlesyndication.com/'):
        pedidos.append(url)
        return route.fulfill(content_type='application/javascript',headers={'Access-Control-Allow-Origin':'*'},
            body="window.adsbygoogle={push(){document.querySelector('ins').dataset.adStatus='filled'}}")
    if not url.startswith(base+'/'):
        return route.abort()
    if route.request.resource_type == 'document':
        return route.fulfill(path=pasta+'/index.html')
    if path.startswith('/assets/') and '..' not in path:
        return route.fulfill(path=pasta+path)
    if path.startswith('/api/v1/fundos/'):
        return route.fulfill(json=dict(nome='Teste',ticker='ABCD11',cnpj='00.000.001/0001-00',
            carteira=[],total_imoveis=0,total_tipos=0,area_total=0,historico=[],segmento='Outros',referencia='2026-09-30'))
    route.abort()

with TemporaryDirectory() as pasta, sync_playwright() as pw:
    subprocess.run(['npx','vite','build','--mode','staging','--outDir',pasta],cwd='frontend',check=True,
        env=dict(os.environ,VITE_ADSENSE_ATIVO='1',VITE_AD_FUNDOS='1234567890',
                 VITE_AD_EXPLORAR='1234567891',VITE_AD_FUNDO='1234567892',VITE_AD_LAYOUT='teste'))
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    for w in (320,1280):
        pedidos.clear()
        p=browser.new_page(viewport=dict(width=w,height=800))
        p.set_default_timeout(5000)
        p.route('**/*',atender)
        p.goto(base+'/fundo/ABCD11')
        aviso=p.locator('.avisoAds')
        expect(aviso).to_be_visible()
        aviso.screenshot(path=f'/tmp/aviso-{w}.png')
        p.get_by_text('Recusar',exact=True).click()
        p.reload()
        expect(p.locator('h1').first).to_be_visible()
        expect(aviso).to_have_count(0)
        assert not pedidos
        p.goto(base+'/privacidade')
        p.get_by_text('Aceitar',exact=True).click()
        assert not pedidos
        p.goto(base+'/fundo/ABCD11')
        bloco=p.locator('ins.adsbygoogle')
        bloco.scroll_into_view_if_needed()
        expect(bloco).to_have_attribute('data-ad-status','filled')
        assert len(pedidos)==1
        bloco.evaluate("el=>el.dataset.adStatus='unfilled'")
        expect(p.locator('.espacoPublicidade')).to_have_count(0)
        p.goto(base+'/privacidade')
        p.get_by_text('Recusar',exact=True).click()
        p.goto(base+'/fundo/ABCD11')
        expect(p.locator('h1').first).to_be_visible()
        expect(bloco).to_have_count(0)
        assert len(pedidos)==1
        p.close()
        print(w,'OK')
