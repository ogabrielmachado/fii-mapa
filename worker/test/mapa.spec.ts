import {expect,it} from 'vitest'
import {limites,mapaOCI} from '../src/mapa'

it('valida caixa oeste,sul,leste,norte',()=>{
  expect(limites('-47.1,-24,-46,-23')).toEqual([-47.1,-24,-46,-23])
  for(const valor of ['',',0,2,3','0,0,0,0','1,1,2,91','1,1,181,2','3,1,2,4','NaN,0,2,3'])
    expect(limites(valor)).toBeNull()
})

it('consulta a geometria persistente enviando apenas os filtros',async()=>{
  const filtros={bbox:[-47,-24,-46,-23],pagina:1,ticker:'',tipo:'',q:''}
  let enviado
  const servico={fetch:async(_:string,init:RequestInit)=>{
    enviado=JSON.parse(String(init.body))
    return Response.json([])
  }} as unknown as Fetcher
  await mapaOCI(servico,filtros)
  expect(enviado).toEqual(filtros)
})

import api from '../src/v1'
import {vi} from 'vitest'

const ponto={id:'1',nome:'Imóvel',endereco:'Rua',tipo:'Casa',qualidade:'',cnpj:'1',
  fundo:'Fundo',referencia:'2026-03-31',segmento:'',ticker:null,precisao:null,area:null,lat:-23,lon:-46}

function ambiente(dados:unknown){
  const prepare=vi.fn(()=>({bind:()=>({all:async()=>({results:[ponto]})})}))
  const fetch=vi.fn(async()=>Response.json(dados))
  return {DB:{prepare},OCI_HISTORICO:{fetch}}
}

it('consulta apenas a OCI para páginas válidas, inclusive vazias',async()=>{
  for(const itens of [[],Array.from({length:31},(_,i)=>({...ponto,id:String(i)}))]){
    const env=ambiente(itens)
    const r=await api.request('/imoveis?localizados=1',{},env)
    expect(r.headers.get('X-Mapa-Origem')).toBe('oci')
    expect(await r.json()).toEqual({itens:itens.slice(0,30),mais:itens.length>30})
    expect(env.DB.prepare).not.toHaveBeenCalled()
  }
})

it('responde 503 sem D1 se a página for inválida ou o túnel falhar',async()=>{
  for(const dados of [null,[ponto,ponto],[{...ponto,lon:0}],[{...ponto,extra:true}],[{id:'1'}],false]){
    const env=ambiente(dados)
    if(dados===false) env.OCI_HISTORICO.fetch.mockRejectedValueOnce(new Error('offline'))
    const r=await api.request('/imoveis?bbox=-47,-24,-45,-22',{},env)
    expect(r.status).toBe(503)
    expect(env.DB.prepare).not.toHaveBeenCalled()
  }
})

it('recusa D1 antes de consultar qualquer origem',async()=>{
  for(const url of ['/imoveis?origem=d1','/imoveis?localizados=1&origem=d1']){
    const env=ambiente([])
    expect((await api.request(url,{},env)).status).toBe(400)
    expect(env.OCI_HISTORICO.fetch).not.toHaveBeenCalled()
    expect(env.DB.prepare).not.toHaveBeenCalled()
  }
})

const carga='a'.repeat(64)
const compacto={lat:-23,lon:-46,registros:3}
it('agrega as contagens sem devolver metadados internos',async()=>{
  const pontos=[compacto,{...compacto,lon:-45,registros:2}]
  const env=ambiente({carga,pontos,interno:true})
  const r=await api.request('/pontos?bbox=-47,-24,-45,-22&q=rua&tipo=Casa&ticker=ABCD11',{},env)
  expect(r.headers.get('Cache-Control')).toBe('no-store')
  expect(r.headers.get('X-Mapa-Origem')).toBe('oci')
  expect(await r.json()).toEqual({carga,pontos,total:5})
  expect(env.OCI_HISTORICO.fetch).toHaveBeenCalledTimes(1)
  expect(env.OCI_HISTORICO.fetch).toHaveBeenCalledWith('http://localhost:8789/pontos',
    expect.objectContaining({body:JSON.stringify({bbox:[-47,-24,-45,-22],ticker:'ABCD11',tipo:'Casa',q:'rua'})}))
})

it('recusa pontos repetidos, inválidos ou fora do recorte',async()=>{
  for(const pontos of [[compacto,compacto],[null],[{...compacto,lat:-25}],
    [{...compacto,registros:0}],[{...compacto,registros:1.5}],[{...compacto,extra:1}],
    Array(901).fill(compacto)]){
    const r=await api.request('/pontos?bbox=-47,-24,-45,-22',{},ambiente({carga,pontos}))
    expect(r.status).toBe(503)
  }
})

it('rejeita filtros inválidos antes do túnel',async()=>{
  for(const url of ['/pontos?pagina=2','/pontos?bbox=0,0,0,1','/pontos?ticker=x',
    '/imoveis?carga='+carga,'/imoveis?localizados=1&carga=x']){
    const env=ambiente([])
    expect((await api.request(url,{},env)).status).toBe(400)
    expect(env.OCI_HISTORICO.fetch).not.toHaveBeenCalled()
  }
})

it('propaga excesso e mudança de carga sem expor a resposta interna',async()=>{
  for(const [url,status] of [['/pontos',422],['/imoveis?localizados=1&carga='+carga,409]] as const){
    const env=ambiente([])
    env.OCI_HISTORICO.fetch.mockResolvedValueOnce(new Response('interno',{status}))
    const r=await api.request(url,{},env)
    expect(r.status).toBe(status)
    expect(await r.text()).not.toContain('interno')
  }
})
