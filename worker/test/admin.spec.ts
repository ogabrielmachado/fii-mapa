import { env } from 'cloudflare:test'
import { it,expect } from 'vitest'
import { generateKeyPair,SignJWT } from 'jose'
import { identity,status,painel } from '../src/admin'
import staging from '../src/staging'

it('exige autenticação inclusive na raiz administrativa',async()=>{
  for(const path of ['/admin','/admin/','/api/admin/status']){
    const response=await staging.request(path,{headers:{'Cf-Access-Authenticated-User-Email':'user@example.org'}},env)
    expect(response.status).toBe(403)
    expect(response.headers.get('cache-control')).toContain('no-store')
  }
})
it('confere emissor, audiência, administrador e expiração',async()=>{
  const pair=await generateKeyPair('RS256')
  const email='user@example.org'
  const secret=JSON.stringify({email,aud:'app1'})
  const check=async(overrides:Record<string,unknown>)=>{
    const token=await new SignJWT({iss:'https://mapafiis.cloudflareaccess.com',aud:'app1',email,type:'app',sub:'user',exp:Math.floor(Date.now()/1000)+300,...overrides})
      .setProtectedHeader({alg:'RS256'}).sign(pair.privateKey)
    return identity(token,secret,async()=>pair.publicKey)
  }
  expect(await check({})).toBe("user")
  for(const item of [{iss:'https://example.org'},{aud:'app2'},{email:'other@example.org'},{exp:1},{type:'other'}])
    expect(await check(item)).toBeNull()
})
const resumo={publicado:'2026-12-25 15:00:00',fundos:1,com_ativos:1,registros:3,
  enderecos:2,invalidos:0,compartilhados:0,repeticoes:1,sem_area:0,historico:4,
  top3_pct:100,periodos_sem_imoveis:0}
const origem=(dados:unknown)=>({fetch:async()=>Response.json(dados)}) as unknown as Fetcher

it('renderiza indicadores e reservas OCI sem vínculo D1',async()=>{
  const servico=(reservas:unknown)=>({fetch:async(url:string)=>Response.json(
    url.endsWith('/reservas')?{reservas}:{...resumo,localizados:1,pendentes:1,falhas:0}
  )}) as unknown as Fetcher
  const dados=await status(servico(35))
  expect(dados).toMatchObject({localizados:1,pendentes:1,reservas:35})
  expect(String(await painel(dados))).toContain('33,33%')
  for(const [usados,restantes,proximoLote] of [[0,1500,100],[1400,100,100],[1401,99,99],[1475,25,25],[1499,1,1],[1500,0,0],[1501,0,0]]){
    const dia=await status(servico(usados))
    expect(dia).toMatchObject({limiteDiario:1500,restantes,proximoLote})
    const pagina=String(await painel(dia))
    expect(pagina).toContain('max="1500"')
    expect(pagina).toContain(`value="${Math.min(usados,1500)}"`)
    expect(pagina).toContain('href="/admin/enderecos?filtro=Com+alertas"')
    expect(pagina).toContain("Painel administrativo")
    expect(pagina.includes('Limite diário atingido')).toBe(!restantes)
    if(restantes===1)expect(pagina).toContain('até 1 consulta.')
  }
  for(const valor of [-1,3001,null,'0',0.5]) await expect(status(servico(valor))).rejects.toThrow()
})

it('mantém saúde fora da API pública e valida os indicadores internos',async()=>{
  const api=(await import('../src/v1')).default
  expect((await api.request('/saude')).status).toBe(404)
  const {indicadores}=await import('../src/indicadores')
  expect(await indicadores(origem(resumo),'saude')).toEqual(resumo)
  for(const dados of [{...resumo,falhas:2},{...resumo,registros:-1},null])
    await expect(indicadores(origem(dados),'saude')).rejects.toThrow()
})

it('separa registros sem localização de chaves pendentes e valida a qualidade',async()=>{
  const fonte=(extras:object)=>({fetch:async(url:string)=>Response.json(
    url.endsWith('/reservas')?{reservas:1500}:{...resumo,localizados:1,pendentes:1,falhas:0,sem_area:1,...extras}
  )}) as unknown as Fetcher
  const pagina=String(await painel(await status(fonte({}))))
  expect(pagina).toContain('Registros sem coordenadas<b>2</b>')
  expect(pagina).toContain('Endereços únicos sem coordenadas<b>1</b>')
  expect(pagina).toContain('66,67%')
  expect(pagina).toContain('filtro=Falhas')
  for(const invalido of [{repeticoes:4},{sem_area:4},{compartilhados:3},{periodos_sem_imoveis:5}])
    await expect(status(fonte(invalido))).rejects.toThrow()
})
