import test from 'node:test'
import assert from 'node:assert/strict'
import {evolucao} from '../frontend/src/evolucao.ts'

const informe=(ano,n,com_area,area_total)=>({data_referencia:ano+'-03-31',total_imoveis:n,com_area,area_total})
const serie=[informe(2026,3,3,120),informe(2022,0,0,null),informe(2024,2,1,100)]

test('ordena sem preencher lacunas e preserva zero registros',()=>{
  const r=evolucao(serie,0,false)
  assert.deepEqual(r.informes.map(h=>h.valor),[0,2,3])
  assert.equal(r.diferenca,3)
  assert.equal(evolucao(serie,2,false).diferenca,1)
  assert.equal(evolucao(serie,1,false).diferenca,null)
  assert.equal(evolucao([],0,false).diferenca,null)
})

test('omite variação com área parcial ou ausente e aceita zero declarado',()=>{
  const r=evolucao(serie,0,true)
  assert.equal(r.inicio.valor,null)
  assert.equal(r.diferenca,null)
  assert.equal(evolucao(serie,2,true).diferenca,null)
  assert.equal(evolucao([serie[0],informe(2027,1,1,0)],0,true).diferenca,-120)
})
