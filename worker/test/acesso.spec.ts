import {it,expect,vi,afterEach} from 'vitest'
import staging from '../src/staging'

const site='https://mapafiis.com'
const headers={'Sec-Fetch-Site':'same-origin','Sec-Fetch-Mode':'same-origin','Sec-Fetch-Dest':'empty',
  'CF-Connecting-IP':'192.0.2.1','User-Agent':'teste','X-Mapa-Fiis':'v2'}
const limite=(success=true)=>({limit:async()=>({success})})
const origem=vi.fn(async()=>Response.json([{tipo:'Casa'}]))
const env={TURNSTILE_SECRET:'teste',SESSAO_SECRET:'x'.repeat(48),POR_IP:limite(),
  POR_SESSAO:limite(),VERIFICACOES:limite(),OCI_HISTORICO:{fetch:origem} as unknown as Fetcher}
const dados={success:true,hostname:'mapafiis.com',action:'consultar'}
const sessao=(d:object=dados)=>{
  // Construir o Request real do workerd antes de simular a resposta de rede.
  vi.stubGlobal('fetch',async(input:RequestInfo,init:RequestInit)=>{
    const request=new Request(input,init)
    if(request.url!=='https://challenges.cloudflare.com/turnstile/v0/siteverify' ||
       request.method!=='POST' || request.redirect!=='manual' ||
       !request.headers.get('Content-Type')?.includes('application/x-www-form-urlencoded'))
      throw Error('Requisição inválida')
    const form=await request.formData()
    if(form.get('response')!=='teste' || form.get('secret')!==env.TURNSTILE_SECRET)
      throw Error('Formulário inválido')
    return Response.json(d)
  })
  return staging.request(site+'/api/sessao',{method:'POST',headers:{...headers,Origin:site,'X-Turnstile-Token':'teste'}},env)
}
afterEach(()=>{vi.unstubAllGlobals();vi.clearAllMocks()})

it('bloqueia leitura direta, navegação, origem externa e ausência de sessão',async()=>{
  for(const h of [{},{...headers,Origin:'https://example.org'},{...headers,'Sec-Fetch-Mode':'navigate'},
    {...headers,'Sec-Fetch-Site':'cross-site'},{...headers,'X-Mapa-Fiis':''}]){
    expect((await staging.request(site+'/api/v1/tipos',{headers:h},env)).status).toBe(403)
  }
  for(const p of ['fundos','pontos','imoveis','tipos','fundos/ABCD11/historico','saude']){
    expect((await staging.request(site+'/api/v1/'+p,{headers},env)).status).toBe(401)
  }
  expect(origem).not.toHaveBeenCalled()
})
it('recusa validações inválidas, de outros domínios ou ações',async()=>{
  for(const d of [{success:false},{hostname:'www.mapafiis.com'},{action:'outra'}]){
    const r=await sessao({...dados,...d})
    expect(r.status).toBe(403)
    expect(r.headers.has('Set-Cookie')).toBe(false)
  }
})
it('valida sessão antes do cache, isola o navegador e limita chamadas',async()=>{
  const r=await sessao()
  expect(r.status).toBe(204)
  const cookie=r.headers.get('set-cookie')!
  expect(cookie).toMatch(/HttpOnly/i)
  expect(cookie).toMatch(/Secure/i)
  expect(cookie).toMatch(/SameSite=Strict/i)
  const h={...headers,Cookie:cookie.split(';')[0]}
  const url=site+'/api/v1/tipos'
  for(let i=0;i<2;i++){
    const ok=await staging.request(url,{headers:h},env)
    expect(ok.status).toBe(200)
    expect(ok.headers.get('cache-control')).toContain('no-store')
    await ok.text()
  }
  expect(origem).toHaveBeenCalledTimes(1)
  expect((await staging.request(url,{headers},env)).status).toBe(401)
  expect((await staging.request(url,{headers:{...h,'User-Agent':'outro'}},env)).status).toBe(401)
  for(const k of ['POR_IP','POR_SESSAO']){
    const resposta=await staging.request(url,{headers:h},{...env,[k]:limite(false)})
    expect(resposta.status).toBe(429)
    expect(resposta.headers.get('Retry-After')).toBe('60')
  }
  expect((await staging.request(site+'/api/v1/saude',{headers:h},env)).status).toBe(404)
  expect((await staging.request(site+'/api/admin/status',{headers:h},env)).status).toBe(403)
})
