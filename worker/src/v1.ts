import {fundoOCI} from './fundo'
import {catalogo} from './catalogo'
import {limites,mapaOCI,pontosOCI} from './mapa'
import {consultarOCI, serieValida} from './historico'
import { Hono } from 'hono'

const api = new Hono<{ Bindings: {OCI_HISTORICO?: Fetcher} }>()
api.use('*',async(c,next)=>{
  if(c.req.query('origem')==='d1') return c.json({erro:'Origem desativada'},400)
  await next()
  if(c.res.ok && !c.res.headers.has('Cache-Control')) c.header('Cache-Control','public, max-age=60')
})
api.onError((_,c)=>c.json({erro:'Consulta indisponível'},503))
api.get('/fundos/:id/historico',async c=>{
  const id=c.req.param('id')
  if(!c.env.OCI_HISTORICO) return c.json({erro:'Consulta indisponível'},503)
  if(!/^(?:[a-zA-Z0-9]{4,12}|\d{2}\.\d{3}\.\d{3}\/\d{4}-\d{2})$/.test(id))
    return c.json({erro:'Identificador inválido'},400)
  const res=await consultarOCI(c.env.OCI_HISTORICO,id)
  if(res.status===404) return c.json({erro:'Fundo não encontrado'},404)
  if(res.status===409) return c.json({erro:'Consulte pelo CNPJ'},409)
  const serie=res.status===200 ? await res.json<Record<string,unknown>[]>() : null
  // Um fundo existente pode ainda não ter referências históricas.
  if(!Array.isArray(serie) || (serie.length>0 && !serieValida(serie)))
    return c.json({erro:'Consulta indisponível'},503)
  c.header('X-Historico-Origem','oci')
  return c.json(serie)
})

api.get('/fundos/:id',async c=>{
  const id=c.req.param('id')
  if(!c.env.OCI_HISTORICO) return c.json({erro:'Consulta indisponível'},503)
  const ficha=await fundoOCI(c.env.OCI_HISTORICO,id)
  if(ficha==='invalido') return c.json({erro:'Identificador inválido'},400)
  if(ficha==='ausente') return c.json({erro:'Fundo não encontrado'},404)
  if(ficha==='ambiguo') return c.json({erro:'Consulte pelo CNPJ'},409)
  if(ficha){
    c.header('X-Fundo-Origem','oci')
    c.header('X-Carteira-Origem','oci')
    const {dados,carteira,historico,ultimo}=ficha
    const incluir=c.req.query('incluir')==='carteira'
    if(incluir) c.header('X-Historico-Origem','oci')
    const areas=carteira.map(i=>i.area_m2).filter((a):a is number=>typeof a==='number')
    return c.json({...dados,...(incluir?{carteira,historico}:{}),
      total_imoveis:carteira.length,
      area_total:incluir?ultimo.area_total:areas.length?areas.reduce((a,b)=>a+b,0):null,
      total_tipos:new Set(carteira.map(i=>i.tipo).filter(t=>incluir?!!t:t!==null)).size})
  }
  return c.json({erro:'Consulta indisponível'},503)
})

api.get('/fundos/:id/imoveis',async c=>{
  const id=c.req.param('id')
  if(!c.env.OCI_HISTORICO) return c.json({erro:'Consulta indisponível'},503)
  const ficha=await fundoOCI(c.env.OCI_HISTORICO,id)
  if(ficha==='invalido') return c.json({erro:'Identificador inválido'},400)
  if(ficha==='ausente') return c.json({erro:'Fundo não encontrado'},404)
  if(ficha==='ambiguo') return c.json({erro:'Consulte pelo CNPJ'},409)
  if(ficha){
    c.header('X-Fundo-Origem','oci')
    c.header('X-Carteira-Origem','oci')
    return c.json(ficha.carteira)
  }
  return c.json({erro:'Consulta indisponível'},503)
})
api.get('/imoveis/:id',async c=>{
  const dados=await catalogo(c.env.OCI_HISTORICO,
    {rota:'detalhe',id:c.req.param('id')})
  if(!dados) return c.json({erro:'Consulta indisponível'},503)
  c.header('X-Mapa-Origem','oci')
  const row=dados[0]
  return row ? c.json(row) : c.json({erro:'Registro não encontrado'},404)
})
api.get('/fundos',async c=>{
  const q=c.req.query('q')?.trim() || ''
  if(q.length>80) return c.json({erro:'Busca longa'},400)
  const dados=await catalogo(c.env.OCI_HISTORICO,
    {rota:'fundos',q})
  if(!dados) return c.json({erro:'Consulta indisponível'},503)
  c.header('X-Mapa-Origem','oci')
  return c.json(dados)
})

api.get('/pontos',async c=>{
  const filtros=c.req.query()
  const {q='',ticker='',tipo=''}=filtros
  const bbox=limites(filtros.bbox)
  if(!bbox || Object.keys(filtros).some(k=>!['q','ticker','tipo','bbox'].includes(k)) ||
     q.length>100 || tipo.length>100 || (ticker && !/^[a-z0-9]{4}11$/i.test(ticker)) ||
     (q+tipo).includes('\0')) return c.json({erro:'Filtro inválido'},400)
  if(!c.env.OCI_HISTORICO) return c.json({erro:'Consulta indisponível'},503)
  const dados=await pontosOCI(c.env.OCI_HISTORICO,{bbox,ticker,tipo,q})
  if(dados==='excesso') return c.json({erro:'Refine a busca ou reduza a área'},422)
  if(!dados) return c.json({erro:'Consulta indisponível'},503)
  c.header('X-Mapa-Origem','oci')
  c.header('Cache-Control','no-store')
  return c.json(dados)
})

api.get('/imoveis',async c=>{
  const {q='',ticker='',tipo='',pagina='1',localizados='0'}=c.req.query()
  if(q.length>100 || tipo.length>100 || (ticker && !/^[a-z0-9]{4}11$/i.test(ticker)) ||
    !/^[1-9]\d{0,2}$/.test(pagina) || !/^[01]$/.test(localizados)) return c.json({erro:'Filtro inválido'},400)
  const carga=c.req.query('carga')
  const recorte=c.req.query('bbox')
  if(carga!==undefined && (!/^[a-f0-9]{64}$/.test(carga) ||
     (recorte===undefined && localizados!=='1'))) return c.json({erro:'Carga inválida'},400)
  const bbox=limites(recorte)
  if(!bbox) return c.json({erro:'Recorte inválido'},400)
  if(!c.env.OCI_HISTORICO) return c.json({erro:'Consulta indisponível'},503)
  const linhas=recorte!==undefined || localizados==='1'
    ? await mapaOCI(c.env.OCI_HISTORICO,{bbox,carga,pagina:+pagina,ticker,tipo,q})
    : await catalogo(c.env.OCI_HISTORICO,{rota:'imoveis',pagina:+pagina,ticker,tipo,q})
  if(linhas==='desatualizado') return c.json({erro:'Atualize o mapa'},409)
  if(carga) c.header('Cache-Control','no-store')
  if(linhas){
    c.header('X-Mapa-Origem','oci')
    return c.json({itens:linhas.slice(0,30),mais:linhas.length>30})
  }
  return c.json({erro:'Consulta indisponível'},503)
})

api.get('/tipos',async c=>{
  const dados=await catalogo(c.env.OCI_HISTORICO,
    {rota:'tipos'})
  if(!dados) return c.json({erro:'Consulta indisponível'},503)
  c.header('X-Mapa-Origem','oci')
  return c.json(dados)
})
export default api
