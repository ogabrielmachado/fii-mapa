import assert from 'node:assert/strict'
import test from 'node:test'
import {agrupar} from '../frontend/src/agrupar.ts'

test('mantém âncoras, ordem, limite de 46 pixels e registros compartilhados',()=>{
  const coords=[[60,0],[0,0],[30,0],[106,0],[-45,0],[0,46]]
  for(let i=0;i<1500;i++)coords.push([i*113%2003-900,i*217%1709-700])
  const locais=new Map(coords.map(([lat,lon],i)=>[String(i),Array(i%3+1).fill({lat,lon,id:i})]))
  for(const zoom of [0.05,1,8]){
    const esperado=[]
    for(const [chave,itens] of locais){
      const {lat,lon}=itens[0]
      const g=esperado.find(v=>Math.hypot(v.x-lat*zoom,v.y-lon*zoom)<46)
      if(g){g.itens.push(...itens);g.quantidade++}
      else esperado.push({x:lat*zoom,y:lon*zoom,chave,posicao:[lat,lon],itens:[...itens],quantidade:1})
    }
    assert.deepEqual(agrupar(locais,([a,b])=>({x:a*zoom,y:b*zoom})),esperado)
  }
})
