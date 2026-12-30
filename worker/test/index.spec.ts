import staging from '../src/staging'
import v1 from '../src/v1'
import { expect, it } from 'vitest'

it('não publica rotas antigas ou replicação no Worker V2',async()=>{
  for(const url of ['/api/stats','/api/fundos','/api/imoveis','/api/interno/revisoes','/api/interno/geocodificacoes']){
    expect((await staging.request(url,{},{})).status).toBe(404)
  }
})

it('recusa filtros inválidos e chamadas administrativas sem acesso', async () => {
  for (const query of ['pagina=-1','ticker=ABC','localizados=2']) {
    expect((await v1.request('/imoveis?'+query,{},{})).status).toBe(400)
  }
  expect((await staging.request('/api/admin/status',{},{})).status).toBe(403)
})

it('recusa a comparação desativada mesmo sem qualquer vínculo',async()=>{
  for(const path of ['fundos','fundos/TEST11','fundos/TEST11/historico','fundos/TEST11/imoveis','imoveis/1','tipos']){
    expect((await v1.request('/'+path+'?origem=d1',{},{})).status).toBe(400)
  }
})
