"""Cobertura do mapa com registros coincidentes e coordenadas incompletas."""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

base = 'http://localhost'
itens = [dict(id=str(i).zfill(24), descricao='Sala '+str(i), endereco='Rua A' if i<3 else 'Rua B',
              tipo='Escritório', area_m2=100, lat=-23 if i<3 else None, lon=-46 if i<2 else None)
         for i in range(4)]
fundo = dict(nome='Fundo de escritórios', ticker='ABCD11', cnpj='00.000.001/0001-00',
             carteira=itens, total_imoveis=4, total_tipos=1, area_total=400,
             historico=[], segmento='Escritórios', referencia='2026-09-30')

def atender(route):
    path = urlsplit(route.request.url).path
    if route.request.resource_type == 'document':
        return route.fulfill(path='frontend/dist-staging/index.html')
    if path.startswith('/assets/') and '..' not in path:
        return route.fulfill(path='frontend/dist-staging'+path)
    if path.startswith('/api/v1/fundos/'):
        return route.fulfill(json=fundo)
    if path.startswith('/api/v1/imoveis/'):
        return route.fulfill(json=dict(itens[2], nome='Sala 2', fundo=fundo['nome'],
                                        ticker='ABCD11', referencia=fundo['referencia']))
    route.abort()

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
    for w in (320, 390, 1280):
        p=b.new_page(viewport=dict(width=w,height=840))
        p.route('**/*',atender)
        p.goto(base+'/fundo/ABCD11')
        cobertura=p.locator('.coberturaFundo')
        expect(cobertura).to_contain_text('2 de 4 no mapa')
        expect(cobertura).to_contain_text('1 ponto distinto')
        expect(p.locator('.avisoAds, .espacoPublicidade, script[src*="googlesyndication"]')).to_have_count(0)
        filtro=p.get_by_label('Filtrar por localização')
        busca=p.get_by_label('Buscar imóvel na carteira')
        filtro.select_option('sem')
        expect(p.locator('.ativos a')).to_have_count(2)
        expect(p.locator('.leaflet-container')).to_have_count(0)
        busca.fill('Rua A')
        expect(cobertura).to_contain_text('0 de 1 no mapa')
        p.locator('.ativos a').click()
        p.get_by_role('button',name='Voltar',exact=False).click()
        expect(filtro).to_have_value('sem')
        expect(busca).to_have_value('Rua A')
        filtro.select_option('com')
        expect(cobertura).to_contain_text('2 de 2 no mapa')
        busca.fill('Rua B')
        expect(p.locator('.ativos')).to_contain_text('Nenhum registro neste filtro')
        expect(cobertura).to_have_count(0)
        filtro.select_option('')
        busca.fill('')
        expect(cobertura).to_contain_text('2 de 4 no mapa')
        p.locator('.avisoBase').wait_for()
        assert p.locator('.avisoBase button').evaluate('e=>e.scrollWidth<=e.clientWidth')
        assert p.locator('.pagina').evaluate('e=>e.scrollWidth<=e.clientWidth')
        p.locator('.paineis').screenshot(path=f'/tmp/cobertura-{w}.png')
        p.close()
        print(w,'OK')
    b.close()
