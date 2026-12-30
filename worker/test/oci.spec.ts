import { ampliar } from '../src/historico'
import { expect, it, vi } from 'vitest'
import api from '../src/v1'

const path='/fundos/00.000.000%2F0001-00/historico'
function consultar(res:Response, url=path){
  const fetch=vi.fn(async()=>res)
  const result=api.request(url+(url.includes('?')?'&':'?')+'origem=oci',{}, {OCI_HISTORICO:{fetch} as unknown as Fetcher})
  return {fetch,result}
}

it('encaminha apenas o identificador ao serviço privado',async()=>{
  const {fetch,result}=consultar(Response.json([]),path+'?extra=externa')
  expect(await (await result).json()).toEqual([])
  expect(fetch).toHaveBeenCalledWith('http://localhost:8789/historico/00.000.000%2F0001-00',expect.objectContaining({redirect:'manual'}))
})
it('recusa identificador inválido antes da consulta',async()=>{
  const {fetch,result}=consultar(Response.json([]),'/fundos/a%2Fb/historico')
  expect((await result).status).toBe(400)
  expect(fetch).not.toHaveBeenCalled()
})
it.each([[404,404],[409,409],[500,503],[200,503]])('trata retorno %i sem revelar o corpo',async(status,esperado)=>{
  const res=await consultar(Response.json({interno:true},{status})).result
  expect(res.status).toBe(esperado)
  expect(await res.text()).not.toContain('interno')
})

const atual={data_referencia:'2026-06-30',revisao:1,total_imoveis:2,area_total:25,com_area:1}
const anterior={...atual,data_referencia:'2024-06-30'}
const origem=(dados:unknown)=>({fetch:async()=>Response.json(dados)}) as unknown as Fetcher
it('amplia a série com o histórico compatível',async()=>{
  expect(await ampliar(origem([anterior,atual]),'teste',[atual])).toEqual([anterior,atual])
})
it('preserva a série local se houver divergência, duplicata ou falha',async()=>{
  const local=[atual]
  for(const dados of [[atual,atual],[anterior,{...atual,revisao:2}],[anterior,{...atual,area_total:null}],[atual,anterior],[],null]){
    expect(await ampliar(origem(dados),'teste',local)).toBe(local)
  }
  expect(await ampliar({fetch:async()=>{throw Error()}} as unknown as Fetcher,'teste',local)).toBe(local)
})

it('serve o histórico padrão sem vínculo D1',async()=>{
  for(const serie of [[anterior,atual],[]]){
    const res=await api.request(path,{}, {OCI_HISTORICO:origem(serie)})
    expect(res.headers.get('X-Historico-Origem')).toBe('oci')
    expect(await res.json()).toEqual(serie)
  }
})

it('não consulta D1 em falhas de transporte, configuração ou validação',async()=>{
  const prepare=vi.fn()
  for(const servico of [undefined,origem([atual,atual]),origem([{...atual,interno:true}]),
    {fetch:async()=>{throw Error('privado')}}]){
    const res=await api.request(path,{}, {DB:{prepare},OCI_HISTORICO:servico})
    expect(res.status).toBe(503)
    expect(await res.json()).toEqual({erro:'Consulta indisponível'})
  }
  expect(prepare).not.toHaveBeenCalled()
})

it('valida a ficha completa e rejeita divergência da carteira',async()=>{
  const dados={cnpj:'1',ticker:'TEST11',nome:'Teste',isin:null,administrador:'Adm',segmento:'',bolsa:'Sim',
    referencia:atual.data_referencia,revisao:1,carga:'a'}
  const item={id:'1',cnpj_fundo:'1',descricao:'Sala',tipo:'Sala',endereco:'Rua',lat:null,lon:null,area_m2:25}
  const carteira=[item,{...item,id:'2',area_m2:null}]
  const consultar=(itens:unknown)=>api.request('/fundos/TEST11?incluir=carteira',{},
    {DB:{prepare:()=>({bind:()=>({first:async()=>null})})},OCI_HISTORICO:origem({...dados,carteira:itens,historico:[atual]})})
  expect(await (await consultar(carteira)).json()).toMatchObject({total_imoveis:2,carteira,total_tipos:1})
  for(const itens of [[item],[item,item],[item,{...item,id:'2',cnpj_fundo:'2'}]])
    expect((await consultar(itens)).status).toBe(503)
})

it.each(['/fundos/TEST11','/fundos/TEST11/imoveis'])('preserva erros da ficha sem D1 em %s', async url=>{
  for(const status of [404,409,500]){
    const fetch=async()=>new Response('interno',{status})
    const res=await api.request(url,{}, {OCI_HISTORICO:{fetch}})
    expect(res.status).toBe(status===500?503:status)
    expect(await res.text()).not.toContain('interno')
  }
})

it('não troca de base quando falta o serviço OCI',async()=>{
  const prepare=vi.fn()
  for(const url of ['/fundos','/fundos/TEST11','/fundos/TEST11/imoveis','/tipos','/imoveis','/imoveis/1']){
    expect((await api.request(url,{}, {DB:{prepare}})).status).toBe(503)
  }
  expect(prepare).not.toHaveBeenCalled()
})
