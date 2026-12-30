import {expect,it,vi} from 'vitest'
import api from '../src/v1'

it.each(['/fundos?q=abc','/tipos?','/imoveis?pagina=2','/imoveis/1?'])('confere %s antes de aceitar OCI',async path=>{
  const row=path.startsWith('/tipos')?{tipo:'Casa'}:path.startsWith('/fundos')?{cnpj:'1',ticker:null,nome:'abc',segmento:'',bolsa:'',referencia:'2026'}:{id:'1',lat:null,lon:null,area:null,precisao:null,ticker:null,nome:'',endereco:'',tipo:'',qualidade:'',cnpj:'1',fundo:'',referencia:'',segmento:''}
  const DB={prepare:vi.fn(()=>({bind(){return this},all:async()=>({results:[row]}),first:async()=>row}))}
  const fetch=vi.fn(async()=>Response.json([row]))
  const env={DB,OCI_HISTORICO:{fetch}}
  const origem=async(s:string)=>(await api.request(path+'&origem='+s,{},env)).headers.get('X-Mapa-Origem')
  expect((await api.request(path,{},env)).headers.get('X-Mapa-Origem')).toBe('oci')
  expect(DB.prepare).not.toHaveBeenCalled()
  fetch.mockClear()
  expect((await api.request(path+'&origem=d1',{},env)).status).toBe(400)
  expect(fetch).not.toHaveBeenCalled()
  expect(await origem('oci')).toBe('oci')
  DB.prepare.mockClear()
  fetch.mockResolvedValueOnce(Response.json([{...row,lat:1}]))
  expect((await api.request(path,{},env)).status).toBe(503)
  expect(DB.prepare).not.toHaveBeenCalled()
  fetch.mockRejectedValueOnce(new Error('offline'))
  expect((await api.request(path,{},env)).status).toBe(503)
  expect(DB.prepare).not.toHaveBeenCalled()
})
