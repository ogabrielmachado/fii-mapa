import assert from 'node:assert/strict'
import test from 'node:test'
import {composicao} from '../frontend/src/composicao.ts'

const informe=(referencia,...tipos)=>({referencia,carteira:tipos.map(tipo=>({tipo}))})

test('preserva registros repetidos, tipos ausentes e o total de cada fundo',()=>{
  const {colunas,tipos,datasDistintas}=composicao([
    informe('2026-09-30','Sala','Sala ',''),
    informe('2026-09-30','Galpão'),
    informe('2026-09-30')
  ])
  assert.deepEqual(tipos,['Sala','Galpão','Sem tipo informado'])
  assert.deepEqual(colunas.map(c=>c.total),[3,1,0])
  assert.equal(colunas[0].contagem.get('Sala'),2)
  assert.equal(datasDistintas,false)
})

test('sinaliza datas distintas mesmo quando as carteiras estão vazias',()=>{
  const resultado=composicao([informe('2026-03-31'),informe('2026-06-30')])
  assert.equal(resultado.datasDistintas,true)
  assert.deepEqual(resultado.tipos,[])
})
