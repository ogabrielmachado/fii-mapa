import {env} from 'cloudflare:test'
import {it,expect} from 'vitest'
import {save,detail,queue,responderRevisao} from '../src/review'
import staging from '../src/staging'

const id='a'.repeat(24)
const url='https://example.org/admin/enderecos/'+id
async function origem(responder:(d:Record<string,unknown>)=>Response){
  const par=await crypto.subtle.generateKey({name:'Ed25519'},true,['sign','verify']) as CryptoKeyPair
  const bytes=await crypto.subtle.exportKey('pkcs8',par.privateKey)
  const fetch=async(destino:string,init:RequestInit)=>{
    expect(destino).toBe('http://localhost:8789/administracao')
    expect(init.redirect).toBe('manual')
    const assinatura=new Headers(init.headers).get('X-Mapa-Assinatura')!
    const body=String(init.body)
    expect(await crypto.subtle.verify('Ed25519',par.publicKey,
      Uint8Array.from(atob(assinatura),c=>c.charCodeAt(0)),new TextEncoder().encode(body))).toBe(true)
    const dados=JSON.parse(body)
    expect(Math.abs(Date.now()/1000-dados.ts)).toBeLessThan(10)
    return responder(dados)
  }
  return {REVISAO_PKCS8:btoa(String.fromCharCode(...new Uint8Array(bytes))),
    OCI_HISTORICO:{fetch} as unknown as Fetcher}
}
function request(fields:Record<string,string>={},origin='https://example.org'){
  const body=new URLSearchParams({lat:'-23,4',lon:'-46.2',motivo:'Conferido',versao:'0',carga:'v',confirmar:'sim',acao:'salvar',...fields}).toString()
  return new Request(url,{method:'POST',body,headers:{origin,'content-length':String(body.length),'content-type':'application/x-www-form-urlencoded'}})
}
it('recusa origem externa, pedido sem identidade e coordenada fora do intervalo',async()=>{
  expect((await staging.fetch(request(),env)).status).toBe(403)
  expect((await save({},id,'user',request({},'https://other.org'))).status).toBe(403)
  for(const lat of ['','1e1','91','-35'])expect((await save({},id,'user',request({lat}))).status).toBe(400)
})
it('assina o autor autenticado, recusa conflitos e envia restauração',async()=>{
  const pedidos:Record<string,unknown>[]=[]
  const servico=await origem(d=>{
    pedidos.push(d)
    return pedidos.length===2?new Response(null,{status:409}):Response.json({ok:true})
  })
  const post=(fields:Record<string,string>)=>save(servico,id,'user',request(fields))
  expect((await post({autor:'outro'})).status).toBe(303)
  expect(pedidos[0]).toMatchObject({rota:'salvar',id,autor:'user',lat:-23.4,lon:-46.2,versao:0,carga:'v'})
  expect((await post({})).status).toBe(409)
  expect((await post({versao:'1',acao:'restaurar'})).status).toBe(303)
  expect(pedidos[2]).toMatchObject({lat:null,lon:null,versao:1})
})
it('exibe o grupo de endereços e escapa o HTML da CVM',async()=>{
  const item={id,chave:'rua a',carga:'v',nome:'<script>',fundo:'ABC',lat:null,lon:null}
  const servico=await origem(d=>{
    if(d.rota==='fila'){
      expect(d).toMatchObject({q:'FUND11',pagina:1,filtro:'Pendentes'})
      return Response.json([{...item,total:2}])
    }
    return Response.json({results:[item,{...item,fundo:'ABCD11'}],log:[]})
  })
  expect(String(await queue(servico,new URL(url+'?q=FUND11')))).toContain('2 registros')
  const page=String(await detail(servico,id))
  expect(page).toContain('ABCD11')
  expect(page).toContain('&lt;script&gt;')
})
it('falha sem assinatura ou com erro da origem e não repete a escrita',async()=>{
  await expect(queue({},new URL(url))).rejects.toThrow()
  let chamadas=0
  const servico=await origem(()=>{chamadas++;return new Response(null,{status:503})})
  await expect(save(servico,id,'user',request())).rejects.toThrow()
  expect(chamadas).toBe(1)
})
it('sugere município só para endereço elegível sem coordenadas, sem preencher a revisão',async()=>{
  const item={id,chave:'rua das flores, 1122 - são paulo',total:6,carga:'v',lat:null,lon:null}
  const servico=await origem(d=>d.rota==='fila'
    ?Response.json([item,{...item,chave:item.chave+' bis'},{...item,lat:-23,lon:-46}])
    :Response.json({results:[item],log:[]}))
  const lista=String(await queue(servico,new URL(url)))
  expect(lista.match(/Sugestão para conferir/g)).toHaveLength(1)
  const pagina=String(await detail(servico,id))
  expect(pagina).toContain('São Paulo · SP')
  expect(pagina).toContain('Pode ser um bairro')
  expect(pagina).toMatch(/name="lat"[^>]*value=""/)
  expect(pagina).toMatch(/name="lon"[^>]*value=""/)
  expect(pagina).not.toContain('checked')
})

it('busca sugestões em blocos sem repetir a linha de continuidade e mantém o contexto',async()=>{
  const paginas:number[]=[]
  const item={id,chave:'Rua das Flores, 423, Curitiba',lat:null,lon:null,total:1}
  const servico=await origem(d=>{
    if(d.rota==='detalhe')return Response.json({results:[item],log:[]})
    expect(d).toMatchObject({q:'ABCD11',filtro:'Pendentes'})
    paginas.push(Number(d.pagina))
    return Response.json(Array.from({length:21},(_,j)=>j===20||j===0&&d.pagina===9
      ?item:{...item,chave:'Sem número'}))
  })
  const busca=new URL(url+'?q=ABCD11&filtro=Com+sugest%C3%A3o&pagina=2')
  const lista=String(await queue(servico,busca))
  expect(paginas.sort((a,b)=>a-b)).toEqual([6,7,8,9,10])
  expect(lista.match(/Curitiba · PR/g)).toHaveLength(1)
  expect(lista).toContain('pagina=3')
  expect(lista).toContain(id+'?q=ABCD11')
  const pagina=String(await detail(servico,id,busca))
  expect(pagina).toContain('/admin/enderecos?q=ABCD11')
  expect(pagina).toContain('pagina=2')
})
it('encerra um bloco curto sem chamadas extras nem próxima página',async()=>{
  let chamadas=0
  const servico=await origem(()=>{chamadas++;return Response.json([])})
  const lista=String(await queue(servico,new URL(url+'?filtro=Com+sugest%C3%A3o')))
  expect(chamadas).toBe(1)
  expect(lista).not.toContain('Próximo bloco')
})

it('confere a linha 21 ao avançar e não mostra uma página deslocada',async()=>{
  const inicio='b'.repeat(24)
  const item={id,chave:'Rua A, 1',total:1}
  const servico=await origem(d=>Response.json(d.pagina===1
    ?[...Array(20).fill(item),{...item,id:inicio}]:[item]))
  const lista=String(await queue(servico,new URL(url+'?q=ABC')))
  expect(lista).toContain('inicio='+inicio)
  const pagina=new URL(url+'?q=ABC&pagina=2&inicio='+inicio)
  const aviso=String(await queue(servico,pagina))
  expect(aviso).toContain('A fila mudou')
  expect(aviso).toContain('q=ABC')
  expect(aviso).not.toContain('Rua A')
  pagina.searchParams.set('inicio',id)
  expect(String(await queue(servico,pagina))).toContain('Rua A')
})
it('descarta bloco de sugestões com descontinuidade entre consultas',async()=>{
  const item={id,chave:'Rua A, 1, Curitiba',total:1}
  const servico=await origem(d=>Response.json(d.pagina===1?Array(21).fill(item):[]))
  const aviso=String(await queue(servico,new URL(url+'?filtro=Com+sugest%C3%A3o')))
  expect(aviso).toContain('Atualizar lista')
  expect(aviso).not.toContain('Rua A')
})
it('preserva o marcador de posição após salvar sem enviá-lo à OCI',async()=>{
  const servico=await origem(d=>{
    expect(d).not.toHaveProperty('inicio')
    return Response.json({ok:true})
  })
  const req=request()
  const destino=url+'?q=ABCD11&filtro=Pendentes&pagina=3&inicio='+id
  const resp=await save(servico,id,'user',new Request(destino,req))
  expect(resp.status).toBe(303)
  expect(resp.headers.get('location')).toContain('pagina=3&inicio='+id)
})

import {alertasEndereco} from '../src/alertas-endereco'

it('distingue campos ausentes dos nomes de vias e de CEP repetido',()=>{
  for(const trecho of ['SN','S.N.','s / n','sem nº','sem número','N/A','Ignorado','não declarada','não informado','0','nº 000'])
    expect(alertasEndereco('Rua das Flores, '+trecho+', Curitiba/PR')).toHaveLength(1)
  expect(alertasEndereco('Rua SN, 100, Curitiba/PR, 80.123-456, CEP 80123456')).toEqual([])
  expect(alertasEndereco('Rua 7 de Setembro, 120, Curitiba/PR')).toEqual([])
  expect(alertasEndereco('Rua A, S/N, 00000-000, CEP 80123-456')).toHaveLength(3)
})

it('filtra pendências com alertas, soma vínculos uma vez e preserva os originais',async()=>{
  const item={id,chave:'Rua A, s/n, não informado, Curitiba',total:4,lat:null,lon:null,
    endereco:'Rua A, S/N, Não informado, Curitiba <PR>',carga:'v',nome:'Unidade',fundo:'Teste'}
  const servico=await origem(d=>{
    if(d.rota==='detalhe')return Response.json({results:[item],log:[]})
    expect(d).toMatchObject({rota:'fila',filtro:'Pendentes',q:'ABC',pagina:1})
    return Response.json([item,{...item,chave:'Rua B, 10, Curitiba'},
      {...item,chave:'Rua C, s/n',lat:-23,lon:-46}])
  })
  const busca=new URL(url+'?q=ABC&filtro=Com+alertas')
  const lista=String(await queue(servico,busca))
  expect(lista).toContain('4 registros vinculados neste bloco')
  expect(lista).toContain('Campo não informado')
  expect(lista).not.toContain('Rua B')
  expect(lista).not.toContain('Rua C')
  const pagina=String(await detail(servico,id,busca))
  expect(pagina).toContain('Rua A, S/N, Não informado, Curitiba &lt;PR&gt;')
  expect(pagina).toContain('filtro=Com+alertas')
  expect(pagina).toContain('Conferir cadastro')
  expect(pagina).toMatch(/name="lat"[^>]*value=""/)
})

it('permite avançar mesmo quando o bloco inteiro não tem alertas',async()=>{
  const servico=await origem(()=>Response.json(Array(21).fill({
    id,chave:'Rua A, 123',total:1,lat:null,lon:null
  })))
  const lista=String(await queue(servico,new URL(url+'?filtro=Com+alertas')))
  expect(lista).toContain('Nenhum alerta neste bloco')
  expect(lista).toContain('pagina=2')
  expect(lista).toContain('inicio='+id)
})

it('separa o decimal da metragem de um número de imóvel zerado',()=>{
  for(const valor of ['Área (m2): 23.000,00','ÁREA (m²): 11.985,0']){
    expect(alertasEndereco('Rua A, 10 - RJ'+valor)).toEqual(['Metragem no campo de endereço'])
  }
  expect(alertasEndereco('Rua A, 00000000')).toEqual(['CEP preenchido com zeros'])
})

it('limita o mapa ao detalhe autorizado e preserva a confirmação da revisão',async()=>{
  const resposta=await staging.request(url,{},env)
  expect(resposta.status).toBe(403)
  expect(resposta.headers.get('Content-Security-Policy')).not.toContain("script-src")
  const item={id,chave:'Rua A',fundo:'ABC',nome:'<script>',lat:-23,lon:-46,carga:'v'}
  const servico=await origem(()=>Response.json({results:[item],log:[]}))
  const pagina=String(await detail(servico,id,new URL(url),'unico'))
  expect(pagina).toContain('nonce="unico" src="/assets/revisao-v1.js"')
  expect(pagina).toContain('&lt;script&gt;')
  expect(pagina).toContain('type="button" id="usarPonto" disabled')
  expect(pagina).toContain('required name="confirmar"')
  expect((await save({},id,'user',request({confirmar:''}))).status).toBe(400)
  expect((await save({},id,'user',request({motivo:' '}))).status).toBe(400)
})

it('prioriza vínculos no bloco sem incluir pontos existentes nem somar registros únicos',async()=>{
  const linha={id,chave:'Rua menor',total:2,lat:null,lon:null}
  const servico=await origem(d=>{
    expect(d).toMatchObject({rota:'fila',filtro:'Pendentes',pagina:1})
    return Response.json([linha,
      {...linha,id:'b'.repeat(24),chave:'Rua isolada',total:1},
      {...linha,id:'c'.repeat(24),chave:'Rua maior',total:12},
      {...linha,id:'d'.repeat(24),chave:'Rua localizada',total:20,lat:-23,lon:-46}])
  })
  const lista=String(await queue(servico,new URL(url+'?filtro=V%C3%A1rios+registros')))
  expect(lista).toContain('14 registros vinculados neste bloco')
  expect(lista).toContain('filtro=V%C3%A1rios+registros')
  expect(lista).not.toContain('Rua isolada')
  expect(lista).not.toContain('Rua localizada')
  expect(lista.indexOf('Rua maior')).toBeLessThan(lista.indexOf('Rua menor'))
})

it('retoma a ficha na seleção e distingue uma linha que saiu da fila',async()=>{
  const outro='b'.repeat(24)
  const itens=[id,outro].map(id=>({id,chave:'Rua A, 10',total:2,lat:null,lon:null}))
  const servico=await origem(d=>Response.json(d.rota==='fila'?itens:{results:[itens[0]],log:[]}))
  const busca=new URL(url+'?filtro=Todos&pagina=2&q=Rua+A&inicio='+id)
  const ficha=String(await detail(servico,id,busca))
  expect(ficha).toContain('inicio='+id+'&amp;retorno='+id+'#retomada')
  for(const alvo of [id,outro,'c'.repeat(24),'invalido']){
    busca.searchParams.set('retorno',alvo)
    const lista=String(await queue(servico,busca))
    expect(lista.includes('Última ficha aberta')).toBe([id,outro].includes(alvo))
    expect(lista.includes('já não aparece')).toBe(alvo==='c'.repeat(24))
    expect(lista.includes('href="#item-'+outro+'"')).toBe(alvo===id)
    expect(lista.includes('Ver paginação')).toBe(alvo===outro)
    expect(lista).toContain('2 endereços · 4 registros na seleção exibida')
  }
})

it('distingue conflito de envio incerto sem repetir a escrita ou expor o formulário',async()=>{
  for(const codigo of [409,503,200]){
    let chamadas=0
    const servico=await origem(()=>{
      chamadas++
      return codigo===200?Response.json({ok:false}):new Response(null,{status:codigo})
    })
    const req=new Request(url+'?filtro=Todos&q=Rua+A&pagina=2&inicio='+id+'&extra=ignorar',request())
    const resp=await responderRevisao(servico,id,'user',req)
    expect(chamadas).toBe(1)
    expect(resp.status).toBe(codigo===409?409:503)
    expect(resp.headers.get('cache-control')).toContain('no-store')
    const corpo=await resp.text()
    expect(corpo).toContain(codigo===409?'foi recusada':'pode ter sido gravada')
    expect(corpo).toContain('q=Rua+A&amp;filtro=Todos&amp;pagina=2&amp;inicio='+id+'#historico')
    expect(corpo).toContain('retorno='+id+'#retomada')
    expect(corpo).not.toMatch(/<form|Conferido|ignorar|-23,4/)
  }
})
it('preserva a recusa de origem, a validação e o redirecionamento de sucesso',async()=>{
  const post=(req:Request)=>responderRevisao(servico,id,'user',req)
  const servico=await origem(()=>Response.json({ok:true}))
  expect((await post(request({},'https://other.org'))).status).toBe(403)
  expect((await post(request({lat:''}))).status).toBe(400)
  expect((await post(request())).status).toBe(303)
})
