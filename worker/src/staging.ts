import {indexavel,lancamento,robots,sitemap} from './seo'
import {protegerHistorico} from './saida'
import {proteger,iniciar,type Protecao} from './acesso'
import {queue,detail,responderRevisao} from './review'
import {identity, painel, status} from './admin'
import v1 from './v1'
import { Hono } from 'hono'

const staging = new Hono<{ Variables: {actor:string, nonce:string, mapa?:boolean}, Bindings: Protecao & { ASSETS?:Fetcher, OCI_HISTORICO?:Fetcher, REVISAO_PKCS8?:string, ADMIN_ACCESS?:string } }>()
staging.use('*', async (c, next) => {
  const url=new URL(c.req.url)
  if(url.hostname==='www.mapafiis.com' || url.hostname==='fii-mapa-v2-staging.gabrielmachado.workers.dev' ||
     (url.hostname==='mapafiis.com' && url.protocol!=='https:')){
    // Nunca encaminhar um formulário assinado ou credenciais entre origens.
    if(!['GET','HEAD'].includes(c.req.method))return c.text('Reabra a ficha em https://mapafiis.com antes de enviar.',403)
    return c.redirect('https://mapafiis.com'+url.pathname+url.search,307)
  }
  await next()
  if(url.pathname.startsWith('/api/v1/') || url.pathname==='/api/sessao'){
    console.log(JSON.stringify({evento:url.pathname==='/api/sessao'?'sessao':'api',status:c.res.status}))
  }
  const pagina=indexavel(url,c.res)
  if(pagina){
    c.res=pagina
    c.header('ETag',undefined)
    c.header('Last-Modified',undefined)
  }
  if(pagina || (lancamento(url) && ['/robots.txt','/sitemap.xml'].includes(url.pathname))) {
    c.header('X-Robots-Tag',undefined)
  } else c.header('X-Robots-Tag', 'noindex, nofollow')
  c.header('X-Content-Type-Options', 'nosniff')
  if(c.res.headers.get('Content-Type')?.startsWith('text/html')){
    c.header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
    c.header('X-Frame-Options', 'DENY')
    if(!c.res.headers.has('Referrer-Policy'))
      c.header('Referrer-Policy', 'strict-origin-when-cross-origin')
    // Preservar a política com nonce do painel e eventuais regras dos ativos.
    c.header('Content-Security-Policy', "frame-ancestors 'none'; base-uri 'none'; object-src 'none'", {append:true})
  }
})
staging.post('/api/sessao',proteger,iniciar)
staging.use('/api/v1/*',proteger)
staging.route('/api/v1', v1)
const politica="default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
for(const path of ['/admin/*','/api/admin/*']){
  staging.use(path,async(c,next)=>{
    c.header('Cache-Control','private, no-store')
    c.header('Content-Security-Policy',politica)
    c.header('Referrer-Policy','no-referrer')
    const actor=await identity(c.req.header('Cf-Access-Jwt-Assertion'),c.env.ADMIN_ACCESS)
    if(!actor)
      return c.json({erro:'Acesso restrito'},403)
    c.set("actor",actor)
    const nonce=crypto.randomUUID()
    c.set('nonce',nonce)
    await next()
    if(c.res.headers.get('content-type')?.startsWith('text/html')){
      c.res=await protegerHistorico(c.res,nonce)
      c.header('Cache-Control','private, no-store')
      c.header('Referrer-Policy','no-referrer')
      const mapa=c.get('mapa')
      c.header('Content-Security-Policy',politica+`; script-src 'nonce-${nonce}'; img-src https://mapafiis.com/favicon.svg`+
        (mapa?" https://tile.openstreetmap.org; style-src-elem 'self' 'unsafe-inline'":""))
    }
  })
}
staging.get('/admin',async c=>{
  try{
    const dados=await status(c.env.OCI_HISTORICO)
    return c.html(painel(dados))
  }catch{return c.json({erro:'Indicadores indisponíveis'},503)}
})
staging.get('/admin/',c=>c.redirect('/admin'))
staging.get('/api/admin/status',async c=>{
  try{
    const dados=await status(c.env.OCI_HISTORICO)
    return c.json(dados)
  }catch{return c.json({erro:'Indicadores indisponíveis'},503)}
})
staging.onError((_,c)=>c.text('Serviço indisponível',503))
staging.get('/admin/enderecos',async c=>c.html(await queue(c.env,new URL(c.req.url))))
staging.get('/admin/enderecos/:id',async c=>{
  const nonce=c.get('nonce')
  const page=await detail(c.env,c.req.param('id'),new URL(c.req.url),nonce)
  if(page)c.set('mapa',true)
  return page?c.html(page):c.notFound()
})
staging.post('/admin/enderecos/:id',c=>responderRevisao(c.env,c.req.param('id'),c.get('actor'),c.req.raw))
// O fallback de navegação da SPA não deve servir HTML no lugar do XML.
staging.get('/robots.txt',async(c,next)=>{
  if(lancamento(new URL(c.req.url)))return c.text(robots)
  await next()
})
staging.get('/sitemap.xml',c=>lancamento(new URL(c.req.url))?sitemap():c.notFound())
staging.get('*',c=>{
  const path=c.req.path
  if(!c.env.ASSETS || /^\/(api|admin)(\/|$)/.test(path))return c.notFound()
  return c.env.ASSETS.fetch(c.req.raw)
})
staging.notFound(c=>c.json({erro:'Rota não encontrada'},404))
export default staging
