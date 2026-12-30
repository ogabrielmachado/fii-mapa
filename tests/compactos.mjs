import {PGlite} from '@electric-sql/pglite'
import {postgis} from '@electric-sql/pglite-postgis'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const db=new PGlite({extensions:{postgis}})
await db.exec(fs.readFileSync('postgres/schema.sql','utf8'))
const mapa=process.argv[2] ? JSON.parse(fs.readFileSync(process.argv[2])) : {
  a:[-23.55,-46.63], b:[-23.55,-46.63], c:[-15.8,-47.9], d:[-3.1,-60.02]
}
await db.exec("INSERT INTO cargas(id,fontes) VALUES('a','{}'); INSERT INTO versao_ativa VALUES(1,'a'); INSERT INTO informes(carga,cnpj,nome,ticker) VALUES('a','1','Fundo','ABCD11')")
await db.query("INSERT INTO geocodificacoes(chave,lat,lon,fonte) SELECT key,(value->>0)::float8,(value->>1)::float8,'teste' FROM jsonb_each($1)",[JSON.stringify(mapa)])
await db.exec("INSERT INTO participacoes(carga,id,cnpj,chave_geo,tipo,nome,endereco) SELECT 'a',chave,'1',chave,'Casa','Rua','Endereco' FROM geocodificacoes")
const sql=fs.readFileSync('postgres/pontos_compactos.sql','utf8')
const query=async (...args)=>(await db.query(sql,args)).rows
const br=[-74,-34,-28,6]
const rows=await query(...br,null,null,null)
const contagem=new Map()
for(const par of Object.values(mapa)){
  const chave=JSON.stringify(par)
  contagem.set(chave,(contagem.get(chave)??0)+1)
}
assert.equal(rows.length,contagem.size)
for(const {lat,lon,registros} of rows){
  assert.equal(registros,contagem.get(JSON.stringify([lat,lon])))
}
assert.deepEqual(await query(...br,'Casa','abcd11','rua'),rows)
assert.deepEqual(await query(...br,'X',null,null),[])
assert.deepEqual(await query(...br,null,'outra',null),[])
assert.deepEqual(await query(...br,null,null,'inexistente'),[])
const {lat,lon}=rows[0]
assert.deepEqual(await query(lon,lat,lon+0.00000001,lat+0.00000001,null,null,null),[rows[0]])
console.log(Object.keys(mapa).length,'registros',rows.length,'locais',JSON.stringify(rows).length,'bytes')
await db.exec(`
  INSERT INTO geocodificacoes(chave,lat,lon,fonte)
    SELECT 'extra'||i,-20,-52+i/10000.0,'teste' FROM generate_series(1,1000) i;
  INSERT INTO participacoes(carga,id,cnpj,chave_geo,tipo,nome,endereco)
    SELECT 'a',chave,'1',chave,'Extra','Rua','Endereco'
    FROM geocodificacoes WHERE chave LIKE 'extra%';
`)
assert.equal((await query(...br,'Extra',null,null)).length,901)
await db.close()
