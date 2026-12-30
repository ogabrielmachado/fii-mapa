import {afterEach,expect,it,vi} from 'vitest'
import staging from '../src/staging'

const origem='https://mapafiis.com'
const html='<html><head><title>V2</title><meta name="description" content="V2"><meta name="robots" content="noindex, nofollow"></head><body><script type="module"></script></body></html>'
const env={ASSETS:{fetch:async()=>new Response(html,{headers:{'Content-Type':'text/html','ETag':'original'}})} as unknown as Fetcher}
const get=(path:string,host=origem)=>staging.request(host+path,{},env)
afterEach(()=>vi.unstubAllGlobals())

it('mantém homologação fechada por padrão',async()=>{
  expect((await get('/')).headers.get('X-Robots-Tag')).toContain('noindex')
  expect((await get('/sitemap.xml')).status).toBe(404)
  expect(await (await get('/robots.txt')).text()).toBe(html)
})
it('publica somente as oito páginas canônicas no lançamento',async()=>{
  vi.stubGlobal('INDEXAR_PORTAL',true)
  const robots=await (await get('/robots.txt')).text()
  expect(robots).toContain('Disallow: /api\nDisallow: /admin')
  expect(robots).toContain('Sitemap: '+origem+'/sitemap.xml')
  const xml=await (await get('/sitemap.xml')).text()
  const urls=['/','/fundos','/comparar','/sobre','/metodologia','/privacidade','/termos','/contato']
  expect([...xml.matchAll(/<loc>(.*?)<\/loc>/g)].map(m=>m[1])).toEqual(urls.map(path=>origem+path))
  for(const path of urls){
    const res=await get(path)
    expect(res.headers.has('X-Robots-Tag')).toBe(false)
    expect(res.headers.has('ETag')).toBe(false)
    expect(res.headers.get('X-Frame-Options')).toBe('DENY')
    const body=await res.text()
    expect(body).toContain('rel="canonical" href="'+origem+path+'"')
    expect(body).toContain('content="index, follow"')
    expect(body).toContain(' · Mapa FIIs</title>')
    expect(body).not.toContain('content="V2"')
    expect(res.headers.get('Permissions-Policy')).toContain('geolocation=()')
    expect(body).toContain('property="og:url" content="'+origem+path+'"')
    expect(body).toContain('property="og:image" content="'+origem+'/marca/mapa-fiis-512.png"')
    const dados=JSON.parse(body.match(/<script type="application\/ld\+json">(.*?)<\/script>/)![1])
    expect(dados.url).toBe(origem+path)
    expect(dados['@type']).toBe(path==='/'?'WebSite':'WebPage')
    expect(body).toContain('<script type="module">')
  }
  for(const path of ['/fundos?q=abc','/carteira','/salvos','/fundo/HGLG11','/admin','/api/v1/saude','/outra']){
    expect((await get(path)).headers.get('X-Robots-Tag')).toContain('noindex')
  }
  expect((await get('/','https://example.com')).headers.get('X-Robots-Tag')).toContain('noindex')
})
