import assert from 'node:assert/strict'
import test from 'node:test'
import { concentracao, cobertura } from '../frontend/src/carteira.ts'

const posicoes = (...valores) => valores.map((centavos, i) => ({cnpj:String(i), centavos}))

test('concentração financeira independe dos informes', () => {
  assert.equal(concentracao([]).efetivos, 0)
  assert.equal(concentracao(posicoes(50,50)).efetivos, 2)
  assert.ok(Math.abs(concentracao(posicoes(90,10)).efetivos - 1/0.82) < 1e-12)
  const carteira = posicoes(10,30,40,20)
  const {ordem, maiores} = concentracao(carteira)
  assert.equal(maiores, 90)
  assert.equal(ordem[0].centavos, 40)
  assert.equal(carteira[0].centavos, 10)
})

test('ponto compartilhado exige fundos distintos com coordenadas completas', () => {
  const a = {cnpj:'A', lat:0, lon:-50}
  const b = {...a, cnpj:'B'}
  assert.equal(cobertura([a,a]).comuns.size, 0)
  assert.deepEqual(cobertura([a,a,b,{...b,lat:null},{...a,lon:null},{...b,lon:-51}]), {
    localizados:4, locais:2, comuns:new Set(['0,-50'])
  })
})
