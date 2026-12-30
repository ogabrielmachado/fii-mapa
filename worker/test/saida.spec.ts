import {it,expect,vi} from 'vitest'
import staging from '../src/staging'

vi.mock('../src/admin',()=>({identity:async()=>'teste',status:async()=>({}),painel:()=>'<head></head>'}))
vi.mock('../src/review',()=>({
  queue:()=>'<head></head>',
  detail:(_:unknown,id:string,url:URL,nonce:string)=>`<head></head><script nonce="${nonce}" src="/mapa.js"></script>`,
  responderRevisao:()=>new Response('<head></head>',{status:409,headers:{'Content-Type':'text/html'}})
}))

it('protege o histórico sem ampliar a política de imagens fora da ficha',async()=>{
  const usados=new Set<string>()
  for(const [path,method] of [['/admin','GET'],['/admin/enderecos','GET'],['/admin/enderecos/a','GET'],['/admin/enderecos/a','POST']]){
    const res=await staging.request(path,{method},{})
    expect(res.status).toBe(method==='POST'?409:200)
    expect(res.headers.get('cache-control')).toContain('no-store')
    const html=await res.text()
    expect(html).toContain('pageshow')
    const nonce=html.match(/nonce="([^"]+)"/)?.[1]
    expect(nonce).toBeTruthy()
    usados.add(nonce!)
    const csp=res.headers.get('content-security-policy')!
    expect(csp).toContain(`script-src 'nonce-${nonce}'`)
    expect(csp).toContain('img-src https://mapafiis.com/favicon.svg')
    expect(csp.includes('https://tile.openstreetmap.org')).toBe(html.includes('/mapa.js'))
    if(html.includes('/mapa.js'))expect(html).toContain(`nonce="${nonce}" src=`)
  }
  expect(usados.size).toBe(4)
})
