import { SignJWT, jwtVerify } from 'jose'
import { getCookie, setCookie } from 'hono/cookie'
import type { Context, MiddlewareHandler } from 'hono'

export type Protecao = {
  TURNSTILE_SECRET?:string
  SESSAO_SECRET?:string
  POR_IP?:RateLimit
  POR_SESSAO?:RateLimit
  VERIFICACOES?:RateLimit
}
type Ambiente = {Bindings:Protecao}
const site='https://mapafiis.com'
const cookie='__Host-mf'
const duracao=2700
const encoder=new TextEncoder()

function navegador(c:Context<Ambiente>){
  const h=c.req.raw.headers
  return new URL(c.req.url).origin===site && h.get('Sec-Fetch-Site')==='same-origin'
    && h.get('Sec-Fetch-Dest')==='empty' && h.get('Sec-Fetch-Mode')==='same-origin'
    && h.get('X-Mapa-Fiis')==='v2' && (!h.has('Origin') || h.get('Origin')===site)
}

async function agente(c:Context<Ambiente>){
  const ua=c.req.header('User-Agent') || ''
  return btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(ua)))))
}

function excesso(c:Context<Ambiente>){
  c.header('Retry-After','60')
  return c.json({erro:'Aguarde um minuto antes de tentar novamente.'},429)
}

export const proteger:MiddlewareHandler<Ambiente>=async(c,next)=>{
  c.header('Cache-Control','private, no-store')
  c.header('Cross-Origin-Resource-Policy','same-origin')
  c.header('X-Content-Type-Options','nosniff')
  const sessao=c.req.path==='/api/sessao'
  if(!navegador(c) || c.req.method!==(sessao?'POST':'GET'))return c.json({erro:'Acesso restrito'},403)
  const {SESSAO_SECRET,POR_IP,POR_SESSAO,VERIFICACOES}=c.env
  const ip=c.req.header('CF-Connecting-IP')
  if(!ip || !SESSAO_SECRET || !POR_IP || !POR_SESSAO || !VERIFICACOES)
    return c.json({erro:'Validação indisponível'},503)
  if(!(await (sessao?VERIFICACOES:POR_IP).limit({key:ip})).success)return excesso(c)
  if(sessao)return next()
  const valor=getCookie(c,cookie)
  let id:string|undefined
  if(valor){
    try{
      const {payload}=await jwtVerify(valor,encoder.encode(SESSAO_SECRET),{
        algorithms:['HS256'],audience:site,issuer:site,requiredClaims:['exp','jti','iat'],maxTokenAge:duracao
      })
      if(payload.ua===await agente(c))id=payload.jti
    }catch{/* A interface pode solicitar uma nova verificação. */}
  }
  if(!id)return c.json({erro:'Sessão necessária'},401)
  if(!(await POR_SESSAO.limit({key:id})).success)return excesso(c)
  if(c.req.url.length>2048)return c.json({erro:'Consulta extensa'},414)
  // Só consultar o cache após autorização. Nunca guardar dados pessoais nem consultas de mapa versionadas.
  const chave=/^\/api\/v1\/(tipos|fundos)$/.test(c.req.path) && !new URL(c.req.url).search
    ? new Request(c.req.url) : null
  if(chave){
    const hit=await caches.default.match(chave).catch(()=>undefined)
    if(hit){
      return new Response(hit.body,{headers:{'Content-Type':'application/json','Cache-Control':'private, no-store',
        'Cross-Origin-Resource-Policy':'same-origin','X-Content-Type-Options':'nosniff'}})
    }
  }
  await next()
  c.header('Cache-Control','private, no-store')
  if(chave && c.res.status===200 && c.res.headers.get('Content-Type')?.includes('application/json')){
    const copia=new Response(c.res.clone().body,{headers:{'Content-Type':'application/json','Cache-Control':'public, max-age=60'}})
    await caches.default.put(chave,copia).catch(()=>{})
  }
}

export async function iniciar(c:Context<Ambiente>){
  const token=c.req.header('X-Turnstile-Token')
  if(!token || token.length>2048 || c.req.header('Origin')!==site)return c.json({erro:'Verificação necessária'},403)
  const {TURNSTILE_SECRET,SESSAO_SECRET}=c.env
  if(!TURNSTILE_SECRET || !SESSAO_SECRET)return c.json({erro:'Verificação indisponível'},503)
  try{
    const res=await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify',{
      method:'POST',redirect:'manual',signal:AbortSignal.timeout(8000),
      body:new URLSearchParams({secret:TURNSTILE_SECRET,response:token,remoteip:c.req.header('CF-Connecting-IP')!})
    })
    if(!res.ok)throw Error()
    const d=await res.json<{success:boolean,hostname:string,action:string}>()
    if(d.success!==true || d.hostname!=='mapafiis.com' || d.action!=='consultar')
      return c.json({erro:'Verificação recusada'},403)
    const assinatura=await new SignJWT({ua:await agente(c)}).setProtectedHeader({alg:'HS256'})
      .setAudience(site).setIssuer(site).setJti(crypto.randomUUID()).setIssuedAt()
      .setExpirationTime(Math.floor(Date.now()/1000)+duracao).sign(encoder.encode(SESSAO_SECRET))
    setCookie(c,cookie,assinatura,{path:'/',secure:true,httpOnly:true,sameSite:'Strict',maxAge:duracao})
    return c.body(null,204)
  }catch{return c.json({erro:'Verificação indisponível'},503)}
}
