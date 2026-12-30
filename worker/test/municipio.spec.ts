import {expect,it} from 'vitest'
import {municipioSugerido} from '../src/municipio'

it('avalia novas chaves da fila sem uma lista de imóveis prévia',()=>{
  expect(municipioSugerido('Rua das Flores, 423 - São Paulo')).toBe('São Paulo · SP')
  expect(municipioSugerido('Av. das Flores, 17, Curitiba')).toBe('Curitiba · PR')
})
it.each(['rua curuça 1.111 - vila maria - são paulo','Rua A, 12, Bom Jesus','Rua A, 12, Atibaia, São Paulo',
  'Rua A, 12, Espírito Santo','Rua A, 12, São Paulo/SP','Rua A, s/n, Curitiba',
  'Rua A, 3 e 4, Curitiba','Rua A, 2, Curitiba, CEP 01000-000 CEP 02000-000',
  'Rua A, sala 32, Curitiba','Rua A, 12, __proto__','Rua A, 12, Bairro Curitiba',
  'Rua A, 12 -A - Curitiba','Rua A, 0, Curitiba','Rua 7 de Setembro, Curitiba'
])('omite sugestão para %s',chave=>expect(municipioSugerido(chave)).toBeNull())
