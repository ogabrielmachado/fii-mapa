import {it,expect} from 'vitest'
import staging from '../src/staging'

const env={ASSETS:{fetch:async()=>new Response('site')} as unknown as Fetcher}
it.each(['https://www.mapafiis.com','http://mapafiis.com','https://fii-mapa-v2-staging.gabrielmachado.workers.dev'])('normaliza %s sem reenviar alterações',async origin=>{
  for(const path of ['/fundos?q=a%20b','/api/v1/saude','/admin','//example.org']){
    const response=await staging.request(origin+path,{},env)
    expect(response.status).toBe(307)
    expect(response.headers.get('Location')).toBe('https://mapafiis.com'+path)
  }
  expect((await staging.request(origin+'/api/admin',{method:'POST'},env)).status).toBe(403)
})
it('separa páginas, API e administração',async()=>{
  const get=(path:string)=>staging.request('https://mapafiis.com'+path,{},env)
  expect(await (await get('/fundos')).text()).toBe('site')
  expect((await get('/api/desconhecida')).status).toBe(404)
  expect((await get('/admin')).status).toBe(403)
})

it.each(['GET','HEAD'])('mantém o sitemap fora da homologação em %s',async method=>{
  const res=await staging.request('https://mapafiis.com/sitemap.xml',{method,headers:{'Sec-Fetch-Mode':'navigate'}},env)
  expect(res.status).toBe(404)
  expect(res.headers.get('X-Robots-Tag')).toBe('noindex, nofollow')
  expect(res.headers.get('Content-Type')).not.toContain('text/html')
})

it.each(['GET','HEAD'])('protege HTML público e preserva restrições existentes em %s',async method=>{
  const assets={fetch:async()=>new Response(null,{headers:{
    'Content-Type':'text/html; charset=utf-8',
    'Content-Security-Policy':"script-src 'self'",
    'Referrer-Policy':'no-referrer'
  }})} as unknown as Fetcher
  const res=await staging.request('https://mapafiis.com/fundos',{method},{ASSETS:assets})
  expect(res.headers.get('X-Frame-Options')).toBe('DENY')
  expect(res.headers.get('X-Content-Type-Options')).toBe('nosniff')
  expect(res.headers.get('Referrer-Policy')).toBe('no-referrer')
  const csp=res.headers.get('Content-Security-Policy')
  expect(csp).toContain("frame-ancestors 'none'")
  expect(csp).toContain("script-src 'self'")
})
