"""Teste isolado após gerar frontend/dist-staging, com 12 registros fictícios."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import parse_qs, urlsplit


def local(route):
    path=urlsplit(route.request.url).path
    if path.startswith('/api/'):
        rows = [dict(
            id=str(i).zfill(24), nome=f'Edifício Bela Vista · Unidade {i}',
            fundo='Fundo de imóveis', ticker=('ABCD11', 'EFGH11')[i % 2],
            cnpj=str(i % 2), lat=-23, lon=-46, referencia='2026-09-30',
            endereco='Rua das Flores, 123', precisao='Edificação',
        ) for i in range(12)]
        busca=parse_qs(urlsplit(route.request.url).query).get('q')
        if path.endswith('/pontos'):
            if busca!=['Compacto']:
                return route.fulfill(status=404,json={})
            consultas.append(path)
            return route.fulfill(json=dict(carga='a'*64,total=32,pontos=[dict(lat=-23,lon=-46,registros=32)]))
        if busca==['Compacto']:
            params=parse_qs(urlsplit(route.request.url).query)
            segunda=params.get('pagina')==['2']
            if 'carga' in params:
                assert params['carga']==['a'*64] and 'bbox' in params
                consultas.append(path)
                if alterada:
                    return route.fulfill(status=409,json={})
            rows=[dict(rows[0],id=str(i).zfill(24)) for i in (range(30,32) if segunda else range(30))]
            return route.fulfill(json=dict(itens=rows,mais=not segunda))
        if busca==['Geral']:
            params=parse_qs(urlsplit(route.request.url).query)
            segunda=params.get('pagina')==['2']
            if 'localizados' in params:
                chamadas.append(params)
                if segunda and falhar=='duplicado':
                    return route.fulfill(json=dict(itens=rows[:1],mais=False))
                if segunda and falhar:
                    return route.fulfill(status=503,json={})
            rows=[dict(rows[0],id=str(i).zfill(24)) for i in (range(30,32) if segunda else range(30))]
            return route.fulfill(json=dict(itens=rows,mais=not segunda))
        if busca in (['Zoom'],['Max']):
            for item in rows[6:]:
                item['lon']=-45.995 if busca==['Zoom'] else -45.99999
        return route.fulfill(json=[] if 'tipos' in path else dict(itens=rows,mais="pagina=2" not in route.request.url))
    if path=='/' or path.startswith('/assets/') and '..' not in path:
        return route.fulfill(path='frontend/dist-staging'+('/index.html' if path=='/' else path))
    route.abort()


if Path("frontend/recuperar-staging.js").read_text() not in Path("frontend/dist-staging/index.html").read_text():
    raise RuntimeError("Execute sh worker/staging.sh --dry-run antes do teste para incluir a recuperação da página.")

with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    # A falha de mosaicos não pode encobrir a ficha nem perder a posição na lista.
    for w,h in [(320,568),(390,844)]:
        page=b.new_page(viewport=dict(width=w,height=h),has_touch=True,is_mobile=True)
        page.set_default_timeout(6000)
        page.route('**/*',lambda r:local(r) if r.request.url.startswith("http://localhost/") else r.abort())
        page.goto('http://localhost/?q=Flores&localizados=1')
        origem=page.get_by_text('Localizar · Edificação').nth(7)
        origem.evaluate("e=>e.scrollIntoView({block:'center'})")
        posicao=origem.bounding_box()
        origem.tap()
        page.locator('.avisoBase').wait_for()
        page.locator('.ficha a').tap(trial=True)
        page.locator('.ficha b').tap(trial=True)
        page.screenshot(path=f'/tmp/ficha-movel-{w}.png')
        page.locator('.fecharFicha').tap()
        page.get_by_text('Todas as páginas',exact=True).wait_for()
        page.get_by_text('Ver lista',exact=True).tap()
        assert origem.evaluate('e=>e===document.activeElement')
        assert origem.bounding_box()==posicao
        assert parse_qs(urlsplit(page.url).query)==dict(q=['Flores'],localizados=['1'])
        page.close()
    for w in (390,1280):
        page=b.new_page(viewport=dict(width=w,height=820))
        page.set_default_timeout(8000)
        page.route('**/*',lambda r:local(r) if r.request.url.startswith("http://localhost/") else r.abort())
        page.goto('http://localhost/?q=Flores&localizados=1')
        origem=page.locator('article footer button').first
        for tecla in ('Escape','Space'):
            origem.press('Enter')
            page.locator('.avisoBase').wait_for()
            page.locator('.ficha a:focus').wait_for()
            if tecla=='Space':
                page.keyboard.press('Tab')
                assert page.get_by_role('button',name='Fechar ficha do imóvel').evaluate('e=>e===document.activeElement')
            page.keyboard.press(tecla)
            page.locator('.ficha').wait_for(state='hidden')
            if w==390:
                page.locator('.alternar:focus').wait_for()
                page.keyboard.press('Enter')
            page.locator('article footer button:focus').wait_for()
            assert origem.evaluate('e=>e===document.activeElement')
        page.close()

    for w in (1280,390,768):
        page=b.new_page(viewport={'width':w,'height':780})
        page.set_default_timeout(5000)
        page.route('**/*',lambda r:local(r) if r.request.url.startswith('http://localhost/') else r.abort())
        page.goto('http://localhost/?localizados=1&q=Flores&bbox=-47,-24,-45,-22')
        filtros = parse_qs(urlsplit(page.url).query)
        if w==390:page.get_by_text('Ver mapa',exact=True).click()
        marker=page.get_by_role('button',name='Ver 12 registros neste ponto')
        nav = page.get_by_role('navigation', name='Páginas do mapa')
        proxima = nav.get_by_role('button', name='Próxima página do mapa')
        anterior = nav.get_by_role('button', name='Página anterior do mapa')
        marker.wait_for()
        assert anterior.is_disabled()
        aviso = page.get_by_role('button',name='Recarregar fundo do mapa')
        aviso.wait_for()
        antes = marker.bounding_box()
        page.route("https://tile.openstreetmap.org/**",lambda r:r.fulfill(
            content_type="image/svg+xml",body='<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"/>'))
        aviso.click()
        page.locator('.leaflet-tile-loaded').first.wait_for()
        aviso.wait_for(state='hidden')
        assert parse_qs(urlsplit(page.url).query) == filtros
        assert marker.bounding_box() == antes
        if w == 390:
            page.screenshot(path='/tmp/paginas.png')
        proxima.click()
        nav.get_by_text('Página 2').wait_for()
        marker.wait_for()
        assert parse_qs(urlsplit(page.url).query) == dict(filtros, pagina=['2'])
        assert proxima.is_disabled()
        anterior.click()
        nav.get_by_text('Página 1').wait_for()
        marker.wait_for()
        assert parse_qs(urlsplit(page.url).query) == dict(filtros, pagina=['1'])
        marker.focus()
        marker.press('Enter')
        d=page.get_by_role('dialog')
        d.wait_for()
        assert d.locator('h2').inner_text() == '12 registros · 2 fundos'
        assert d.locator('li').count() == 12
        assert d.evaluate('(e)=>e.scrollWidth === e.clientWidth')
        if w==390:page.screenshot(path='/tmp/point.png')
        page.keyboard.press('Escape')
        d.wait_for(state='hidden')
        assert marker.evaluate('(m)=>m===document.activeElement')
        marker.click()
        d.locator('li').last.get_by_role('link').last.click()
        page.wait_for_url('**/imovel/*')
        assert page.url.endswith('/imovel/' + str(11).zfill(24))
        page.goto('http://localhost/?q=Flores&localizados=1&pagina=2&bbox=-47,-24,-45,-22')
        area=page.get_by_label("Área do mapa",exact=True)
        assert area.input_value() == '-47,-24,-45,-22'
        area.select_option(label="São Paulo e entorno")
        page.locator("article").first.wait_for()
        assert parse_qs(urlsplit(page.url).query)==dict(filtros,bbox=['-46.85,-23.8,-46.36,-23.36'])
        assert area.evaluate("e=>e.closest('.filtros').scrollWidth<=e.closest('.filtros').clientWidth")
        page.screenshot(path=f"/tmp/area-{w}.png")
        area.select_option(label="Sem recorte")
        assert parse_qs(urlsplit(page.url).query)==dict(q=['Flores'],localizados=['1'])
        page.goto('http://localhost/?q=Zoom&localizados=1&bbox=-47,-24,-45,-22')
        if w==390:page.get_by_text('Ver mapa',exact=True).click()
        conjunto=page.get_by_role('button',name='Ampliar 2 locais com 12 registros')
        conjunto.wait_for()
        page.screenshot(path=f'/tmp/zoom-{w}.png')
        with page.expect_response(lambda r:'/api/v1/imoveis?' in r.url):
            if w==390:conjunto.click()
            else:conjunto.press('Enter')
        page.locator('.semMapa').wait_for(state='hidden')
        separados=page.get_by_role('button',name='Ver 6 registros neste ponto')
        separados.nth(1).wait_for()
        assert separados.count()==2
        busca=parse_qs(urlsplit(page.url).query)
        assert busca['q']==['Zoom'] and busca['localizados']==['1']
        assert busca['bbox']!=['-47,-24,-45,-22']
        separados.first.click()
        page.get_by_role('dialog').get_by_text('6 registros · 2 fundos').wait_for()
        page.goto('http://localhost/?q=Max&bbox=-47,-24,-45,-22')
        if w==390:page.get_by_text('Ver mapa',exact=True).click()
        with page.expect_response(lambda r:'/api/v1/imoveis?' in r.url):
            conjunto.click()
        page.locator('.semMapa').wait_for(state='hidden')
        page.get_by_role('button',name='Ver 2 locais com 12 registros').click()
        page.get_by_role('dialog').get_by_text('coordenadas próximas',exact=False).wait_for()
        assert page.get_by_role('dialog').locator('li').count()==12
        chamadas=[]
        falhar=True
        page.goto('http://localhost/?q=Geral')
        if w==390:page.get_by_text('Ver mapa',exact=True).click()
        toggle=page.get_by_role('button',name='Todas as páginas')
        toggle.click()
        page.get_by_role('alert').wait_for()
        assert page.locator('.pontoCvm').count()==0
        falhar='duplicado'
        page.get_by_role('button',name='Tentar novamente').click()
        page.get_by_role('alert').wait_for()
        assert len(chamadas)==4 and not page.locator('.pontoCvm').count()
        falhar=False
        page.get_by_role('button',name='Tentar novamente').click()
        total=page.get_by_role('button',name='Ver 32 registros neste ponto')
        total.wait_for()
        page.screenshot(path=f'/tmp/todas-{w}.png')
        if w==390:page.get_by_text('Ver lista',exact=True).click()
        page.get_by_role('button',name='Próxima',exact=True).click()
        page.wait_for_url('**pagina=2')
        page.locator('article').first.wait_for()
        if w==390:page.get_by_text('Ver mapa',exact=True).click()
        total.click()
        assert page.get_by_role('dialog').locator('li').count()==32
        page.keyboard.press('Escape')
        page.locator('.leaflet-control-zoom-out').click()
        page.wait_for_url('**bbox=*')
        total.wait_for()
        page.get_by_text('Remover recorte',exact=True).click()
        page.wait_for_timeout(600)
        assert len(chamadas)==6
        if w!=390:
            page.get_by_role('button',name='Próxima',exact=True).click()
            page.wait_for_url('**pagina=2')
        else:
            page.get_by_text('Ver lista',exact=True).click()
            page.get_by_role('button',name='Próxima',exact=True).click()
            page.wait_for_url('**pagina=2')
            page.get_by_text('Ver mapa',exact=True).click()
        toggle.click()
        page.get_by_role('button',name='Ver 2 registros neste ponto').wait_for()
        if w==1280:
            pendentes=[]
            page.route('**/*localizados=1&q=Geral&pagina=2',lambda r:pendentes.append(r))
            with page.expect_request('**/*localizados=1&q=Geral&pagina=2'):
                toggle.click()
            page.get_by_text('Carregando localizados… 30').wait_for()
            with page.expect_event('requestfailed',predicate=lambda r:r==pendentes[0].request):
                page.get_by_role('searchbox').fill('Zoom')
            pendentes[0].fulfill(json=dict(itens=[],mais=False))
            page.get_by_role('alert').wait_for()
            assert not page.locator('.pontoCvm').count()
        consultas=[]
        alterada=False
        page.goto('http://localhost/?q=Compacto')
        if w==390:page.get_by_text('Ver mapa',exact=True).click()
        toggle.click()
        total.wait_for()
        assert consultas==['/api/v1/pontos']
        page.locator('.totalMapa').get_by_text('32 registros · 1 local').wait_for()
        total.click()
        page.get_by_role('dialog').locator('li').last.wait_for()
        assert page.get_by_role('dialog').locator('li').count()==32
        assert consultas==['/api/v1/pontos','/api/v1/imoveis','/api/v1/imoveis']
        page.keyboard.press('Escape')
        alterada=True
        total.click()
        page.get_by_role('dialog').get_by_role('alert').wait_for()
        assert not page.get_by_role('dialog').locator('li').count()
        page.get_by_role('button',name='Atualizar mapa').click()
        total.wait_for()
        assert consultas.count('/api/v1/pontos')==2
        print(w, 'OK')
        page.close()

    # O fallback SPA devolve HTML para um módulo de uma publicação anterior.
    for modulo,persistente in [(m,p) for m in ("index","jsx-runtime","Explorar") for p in (False,True)]:
        page=b.new_page()
        page.set_default_timeout(6000)
        tentativas=[]
        def interceptar(route):
            url=route.request.url
            if not url.startswith('http://localhost/'):
                return route.abort()
            if route.request.resource_type=='document':
                tentativas.append(url)
            if '/assets/'+modulo+'-' in url and url.endswith('.js'):
                if persistente or len(tentativas)==1:
                    return route.fulfill(content_type='text/html',body='<html></html>')
            return local(route)
        page.route('**/*',interceptar)
        url='http://localhost/?q=Flores&localizados=1&pagina=2'
        page.goto(url,wait_until='commit')
        if persistente:
            page.get_by_role('button',name='Tentar novamente').wait_for()
        else:
            page.locator('article').first.wait_for()
        assert page.url==url and len(tentativas)==2
        page.close()
        print('Recarga OK', modulo, persistente)
