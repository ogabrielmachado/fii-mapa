import {cabecalho, estiloCabecalho} from './cabecalho'
import {alertasEndereco} from './alertas-endereco'
import {municipioSugerido} from './municipio'
import {consultar,type OrigemRevisao} from './review-origin'
import {html} from 'hono/html'

const root='/admin/enderecos'
function page(content:ReturnType<typeof html>){
  return html`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <meta name="viewport" content="width=device-width,initial-scale=1"><title>Revisão de endereços · Mapa FIIs</title>
  <style>
  *{box-sizing:border-box}body{margin:0;background:#f4f8f9;font:15px/1.5 system-ui;color:#143548}
  h1,h2{color:#10203b;letter-spacing:-.4px}
  button:hover{box-shadow:0 0 0 2px #83d6c4}
  nav{padding:12px 0 24px}
  @media(max-width:450px){main h1{font-size:21px}}
  main{margin:32px auto;width:min(92%,960px);overflow-wrap:anywhere}
  a{color:#006853;font-weight:600}h1{font-size:26px;line-height:1.2}h2{font-size:18px}
  article,form{padding:18px;border:1px solid #d7e4e8;background:white;border-radius:12px;margin:12px 0}
  .contexto{display:flex;gap:8px 16px;flex-wrap:wrap;padding:12px 16px;background:#e4f3ef;border-radius:10px;color:#105444}
  #retomada{scroll-margin-top:18px;border:2px solid #007459}
  .retorno{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;background:#e4f3ef;padding:10px;border-radius:8px;margin-bottom:14px}
  .retorno b{color:#105444}
  article:target{scroll-margin-top:18px;outline:3px solid #007459}
  .row label{min-width:0;max-width:100%}
  aside{padding:10px 14px;background:#fff4d9;color:#674605;border-left:4px solid #ce901c;border-radius:5px;margin:10px 0}
  .row{display:flex;flex-wrap:wrap;gap:14px;align-items:end}.grow{flex:1 1 210px}
  input:not([type=checkbox]),select,button{font:inherit;color:inherit;padding:10px;border:1px solid #9fb4bc;border-radius:8px;background:white;max-width:100%}
  input:not([type=checkbox]),select{display:block;width:100%;margin-top:4px}
  button{background:#006853;color:white;cursor:pointer;font-weight:600}
  small{font-size:13px;color:#485e6b}p{margin:8px 0}summary{cursor:pointer}label{display:block}
  ${estiloCabecalho}</style></head><body>${cabecalho}
  <main>${content}</main></body></html>`
}

type Row={id:string,chave:string,total:number,precisao:string|null,lat:number|null,lon:number|null}
async function sugestao(item:Row,detalhe=false){
  if(item.lat!=null || item.lon!=null || !item.chave)return ''
  const local=municipioSugerido(item.chave)
  if(!local)return ''
  return html`<aside><b>Sugestão para conferir · <span style="display:inline-block;max-width:100%">${local}</span></b>
    ${detalhe?html`<p>O nome no endereço coincide com um município do catálogo. Pode ser um bairro. Verifique o município, a UF e as coordenadas em uma fonte independente antes de salvar.</p>`:''}</aside>`
}

function alertas(item:Row,detalhe=false){
  const motivos=alertasEndereco(item.chave)
  if(!motivos.length)return ''
  return html`<aside aria-label="Alertas do endereço"><b>Conferir cadastro</b>
    <ul style="margin:4px 0;padding-left:20px">${motivos.map(m=>html`<li>${m}</li>`)}</ul>
    ${detalhe?html`<p>Compare os endereços originais abaixo e confira uma fonte independente. Um alerta pode se referir a um complemento. Salvar coordenadas mantém o texto da CVM.</p>`:''}</aside>`
}

const comSugestao='Com sugestão'
const comAlertas='Com alertas'
const varios='Vários registros'
const emBlocos=(filtro:string)=>[comSugestao,comAlertas,varios].includes(filtro)
const filtros=['Pendentes',varios,comSugestao,comAlertas,'Manuais','Sem confirmação','Falhas','Todos']
function pesquisa(url:URL){
  const q=(url.searchParams.get('q')||'').trim().slice(0,100)
  const filtro=filtros.find(f=>f===url.searchParams.get('filtro'))||'Pendentes'
  const n=Number(url.searchParams.get('pagina')||1)
  const num=Number.isInteger(n)&&n>=1&&n<=(emBlocos(filtro)?200:1000)?n:1
  const params=(i:number)=>'?'+new URLSearchParams({q,filtro,pagina:String(i)})
  const inicio=url.searchParams.get('inicio')||''
  const atual=params(num)+(/^[a-f0-9]{24}$/.test(inicio)?'&inicio='+inicio:'')
  return {q,filtro,num,params,atual}
}

export async function queue(env:OrigemRevisao,url:URL){
  const {q,filtro,num,params,atual}=pesquisa(url)
  const porBloco=emBlocos(filtro)
  async function ler(pagina:number){
    const rows=await consultar<Row[]>(env,{rota:'fila',q,pagina,filtro:porBloco?'Pendentes':filtro})
    if(!Array.isArray(rows)||rows.length>21||rows.some(i=>typeof i.chave!=='string'||!Number.isSafeInteger(i.total)||i.total<1||!/^[a-f0-9]{24}$/.test(i.id)))
      throw Error('Fila inválida')
    return rows
  }
  // A API traz 20 itens e um indicador de continuidade. Limite de cinco leituras.
  const inicio=porBloco?(num-1)*5+1:num
  const primeira=await ler(inicio)
  // A primeira linha esperada vem da leitura anterior, antes do filtro local.
  const esperado=url.searchParams.get('inicio')
  const link=(i:number)=>root+params(i)
  const mudou=()=>page(html`<h1>A fila mudou</h1>
    <p>Os endereços mudaram de posição durante a revisão. Confira novamente o trecho anterior para evitar pular pendências.</p>
    <nav class="row"><a href="${link(Math.max(1,num-1))}">${num===1?'Atualizar lista':'Voltar e conferir'}</a>
    ${num>2?html`<a href="${link(1)}">Recomeçar a busca</a>`:''}</nav>`)
  if(esperado && esperado!==primeira[0]?.id)return mudou()
  const paginas=porBloco && primeira.length>20
    ? [primeira,...await Promise.all([1,2,3,4].map(i=>ler(inicio+i)))] : [primeira]
  // Cada consulta tem sua própria leitura da OCI. A linha 21 deve abrir a página seguinte.
  if(paginas.some((p,i)=>i>0 && paginas[i-1][20]?.id!==p[0]?.id))return mudou()
  const proximo=paginas.at(-1)![20]
  const mais=proximo && num<(porBloco?200:1000)
  const bloco=paginas.flatMap(p=>p.slice(0,20))
  const results=porBloco?bloco.filter(i=>{
    if(i.lat!=null || i.lon!=null)return false
    if(filtro===varios)return i.total>1
    if(filtro===comAlertas)return alertasEndereco(i.chave).length>0
    return !!municipioSugerido(i.chave)
  }):bloco
  if(filtro===varios)results.sort((a,b)=>b.total-a.total)
  const retorno=url.searchParams.get('retorno')||''
  const retomando=/^[a-f0-9]{24}$/.test(retorno)
  const indice=retomando?results.findIndex(i=>i.id===retorno):-1
  const descricao=filtro===varios?'com vários registros':filtro===comAlertas?'com alertas':'com sugestão'
  const vinculados=results.reduce((n,i)=>n+i.total,0)
  return page(html`<h1>Revisão de endereços</h1><p>Selecione um endereço para conferir os registros da CVM que compartilham a chave de endereço.</p>
    <form class="row"><label class="grow">Buscar<input name="q" maxlength="100" placeholder="Endereço, imóvel ou ticker" value="${q}"></label>
    <label>Situação<select name="filtro">${filtros.map(f=>html`<option ${f===filtro?'selected':''}>${f}</option>`)}</select></label>
    <button>Filtrar</button><a href="${root}">Limpar filtros</a></form>
    <div class="contexto"><b>${porBloco?'Bloco':'Página'} ${num} · ${filtro}</b>
      <span>${results.length} ${results.length===1?'endereço':'endereços'} · ${vinculados} ${vinculados===1?'registro':'registros'} na seleção exibida</span></div>
    ${retomando && indice<0?html`<aside id="retomada" role="status">O endereço aberto anteriormente já não aparece nesta seleção. Confira a lista atual antes de continuar.</aside>`:''}
    ${porBloco?html`<p>${bloco.length} ${bloco.length===1?'pendência analisada':'pendências analisadas'} neste bloco · ${results.length} ${descricao}</p>`:''}
    ${filtro===varios?html`<p><b>${vinculados} registros vinculados neste bloco</b> · Ordem decrescente por quantidade de registros.</p>
    <p>A mesma chave pode reunir unidades distintas. Confira todos os registros antes de aplicar um ponto.</p>
    ${!results.length&&mais?html`<p>Nenhum grupo neste bloco. Confira o próximo bloco.</p>`:''}`:''}
    ${filtro===comAlertas?html`<p>Triagem de pendências com indicação de número ausente, campo não informado, zeros, metragem ou CEPs diferentes. Cada endereço aparece uma vez, mesmo com vários alertas.</p>
    <p><b>${vinculados} ${vinculados===1?'registro vinculado':'registros vinculados'} neste bloco</b></p>
    ${!results.length&&mais?html`<p>Nenhum alerta neste bloco. Confira o próximo bloco.</p>`:''}`:''}
    ${results.length||porBloco?'':html`<p>Nenhum endereço encontrado. Experimente o filtro Todos.</p>`}
    ${await Promise.all(results.map(async (i,pos)=>html`<article id="${pos===indice?'retomada':'item-'+i.id}" tabindex="-1">
    ${pos===indice?html`<div class="retorno"><b>Última ficha aberta · ${pos+1} de ${results.length}</b>
      ${results[pos+1]?html`<a href="#item-${results[pos+1].id}">Ir ao endereço seguinte ↓</a>`:html`<a href="#paginacao">Ver paginação ↓</a>`}</div>`:''}
    <a href="${root}/${i.id}${atual}">${i.chave}</a>
    <p>${i.total} ${i.total===1?'registro':'registros'} · ${i.precisao||'Aguardando consulta'}</p>${alertas(i)}${await sugestao(i)}</article>`))}
    <nav id="paginacao" class="row">${num>1?html`<a href="${link(num-1)}">Anterior</a>`:''}${porBloco?'Bloco':'Página'} ${num}
    ${mais?html`<a href="${link(num+1)}&amp;inicio=${proximo.id}">${porBloco?'Próximo bloco':'Próxima'}</a>`:''}</nav>`)
}

type Entry=Row & {carga:string,nome:string,endereco:string,fundo:string}
type Change={id:number,criado:string,motivo:string,lat:number|null,lon:number|null}
export async function detail(env:OrigemRevisao,id:string,url?:URL,nonce?:string){
  const busca=url?pesquisa(url):null
  const sufixo=busca?.atual??''
  if(!/^[a-f0-9]{24}$/.test(id))return null
  const dados=await consultar<{results:Entry[],log:Change[]}>(env,{rota:'detalhe',id},404)
  if(!dados)return null
  const {results,log}=dados
  if(!Array.isArray(results)||!results.length||!Array.isArray(log)||log.length>20)
    throw Error('Detalhe inválido')
  const item=results[0]
  const volta=root+sufixo+(sufixo?'&':'?')+'retorno='+id+'#retomada'
  return page(html`<a href="${volta}">← Endereços</a><h1>${item.chave}</h1>
    <p>Localização atual · ${item.precisao||'Pendente'} ${item.lat==null?'':item.lat+', '+item.lon}</p>
    ${alertas(item,true)}
    ${await sugestao(item,true)}
    <article><h2>Registros afetados (${results.length})</h2>
    ${results.map(i=>html`<p><b>${i.fundo}</b> · ${i.nome}<br><small>${i.endereco}</small></p>`)}</article>
    <form id="revisao" method="post" action="${root}/${id}${sufixo}">
    <input type="hidden" name="carga" value="${item.carga}"><input type="hidden" name="versao" value="${log[0]?.id??0}">
    <h2>Confirmar localização</h2><p>A coordenada manual prevalece sobre a automática nas próximas cargas para este endereço.</p>
    ${nonce?html`<link rel="stylesheet" href="/assets/revisao-v1.css">
    <script defer nonce="${nonce}" src="/assets/revisao-v1.js"></script>
    <button type="button" id="abrirMapa" hidden>Abrir mapa para revisão</button>
    <div id="painelMapa" hidden>
      <p>Amplie até o nível da rua e clique no imóvel. Pelo teclado, use as setas e as teclas + e − para posicionar a mira.</p>
      <div id="mapaRevisao" role="region" aria-label="Mapa para revisão de coordenadas"></div>
      <p id="erroMosaico" hidden>Mapa incompleto. Verifique a localização em uma fonte independente.</p>
      <p role="status" id="avisoMapa"></p>
      <div class="row">
        <button type="button" id="marcarCentro">Marcar centro</button>
        <button type="button" id="usarPonto" disabled>Usar este ponto</button>
        <button type="button" id="cancelarPrevia" hidden>Descartar prévia</button>
        <button type="button" id="centralizar">Ver coordenadas no mapa</button>
        <button type="button" id="desfazerPonto">Desfazer alteração</button>
      </div>
    </div>`:''}
    <div class="row"><label class="grow">Latitude<input name="lat" inputmode="decimal" placeholder="−23,000000" value="${item.lat??''}"></label>
    <label class="grow">Longitude<input name="lon" inputmode="decimal" placeholder="−46,000000" value="${item.lon??''}"></label></div>
    <p><label>Motivo ou fonte da revisão<input required name="motivo" minlength="5" maxlength="300"></label></p>
    <p><label><input type="checkbox" required name="confirmar" value="sim"> Conferi todos os registros afetados.</label></p>
    <div class="row"><button name="acao" value="salvar">Salvar coordenadas</button>
    ${log[0]?.lat!=null?html`<button name="acao" value="restaurar" style="background:#854229">Voltar ao dado automático</button>`:''}</div></form>
    ${nonce?html`<dialog id="conferencia" aria-labelledby="tituloConferencia">
      <h2 id="tituloConferencia">Conferir alteração</h2>
      <b>${item.chave}</b>
      <aside>Esta alteração vale para ${results.length===1?'1 registro':html`todos os ${results.length} registros`} deste endereço.</aside>
      <p>Localização atual<br><b>${item.lat==null?'Sem coordenadas':item.lat+', '+item.lon}</b></p>
      <p>Após a confirmação<br><b id="destinoPonto"></b></p>
      <p>Motivo ou fonte<br><b id="fontePonto"></b></p>
      <div class="row"><button type="button" id="editarPonto" autofocus>Voltar à edição</button>
      <button type="submit" form="revisao" name="acao" id="confirmarPonto">Confirmar alteração</button></div>
    </dialog>`:''}
    <h2 id="historico">Últimas 20 revisões</h2>${log.length?'':'Nenhuma revisão manual.'}
    ${log.map(i=>html`<article><b>${i.lat==null?'Retorno ao automático':i.lat+', '+i.lon}</b> · ${i.criado} UTC<p>${i.motivo}</p></article>`)}`)
}

function coord(s:string){
  const valor=s.trim().replace(',','.').replace('−','-')
  return /^-?\d{1,3}(\.\d{1,12})?$/.test(valor)?Number(valor):NaN
}

export async function save(env:OrigemRevisao,id:string,actor:string,req:Request){
  const url=new URL(req.url)
  if(req.headers.get('origin')!==url.origin || req.headers.get('content-type')?.split(';')[0]!=='application/x-www-form-urlencoded')
    return new Response('Origem inválida',{status:403})
  if(Number(req.headers.get('content-length')??Infinity)>4096) return new Response('Formulário muito grande',{status:413})
  const form=new URLSearchParams(await req.text())
  const action=form.get('acao'),reason=form.get('motivo')?.trim()||'',version=form.get('versao')||''
  const reset=action==='restaurar'
  const lat=coord(form.get('lat')||''),lon=coord(form.get('lon')||'')
  if(form.get('confirmar')!=='sim'||reason.length<5||reason.length>300||!/^\d{1,15}$/.test(version)
    ||(!reset && (action!=='salvar'||!(lat>=-34&&lat<=6&&lon>=-74&&lon<=-28))))
    return new Response('Confira as coordenadas, o motivo e a confirmação.',{status:400})
  if(!actor || !/^[a-f0-9]{24}$/.test(id))return new Response('Pedido inválido',{status:400})
  const result=await consultar<{ok:boolean}>(env,{rota:'salvar',id,autor:actor,motivo:reason,
    carga:form.get('carga'),versao:Number(version),lat:reset?null:lat,lon:reset?null:lon},409)
  if(result && result.ok!==true)throw Error('Resposta inválida')
  if(!result)return new Response('Dados alterados. Reabra o endereço antes de salvar.',{status:409})
  const busca=pesquisa(url)
  return new Response(null,{status:303,headers:{location:root+'/'+id+(url.search?busca.atual:'')}})
}

// Após um envio incerto, ofereça apenas leituras. A origem pode já ter gravado.
export async function responderRevisao(env:OrigemRevisao,id:string,actor:string,req:Request){
  if(!actor || !/^[a-f0-9]{24}$/.test(id))return new Response('Pedido inválido',{status:400})
  const url=new URL(req.url)
  const resposta=await save(env,id,actor,req).catch(()=>new Response(null,{status:503}))
  const status=resposta.status
  if(status!==409 && status!==503 && status!==400)return resposta
  const contexto=pesquisa(url).atual
  const ficha=root+'/'+id+contexto
  const fila=root+contexto+'&retorno='+id+'#retomada'
  const titulo=status===409?'Os dados mudaram durante a revisão':
    status===400?'Confira os dados da revisão':'Gravação sem confirmação'
  const mensagem=status===409?'A carga ou a versão desta ficha mudou. A alteração enviada foi recusada.':
    status===400?'O formulário foi recusado. Confira as coordenadas, o motivo e a confirmação dos registros.':
    'A resposta do serviço não confirmou o resultado. A alteração pode ter sido gravada.'
  const corpo=page(html`<article>
    <h1>${titulo}</h1><p>${mensagem}</p>
    ${status===400?'':html`<aside>Confira as coordenadas atuais e as últimas revisões antes de fazer uma nova alteração. Evite recarregar esta página para não reenviar o formulário.</aside>`}
    <nav class="row" aria-label="Opções de revisão">
      <a href="${ficha}">Reabrir ficha</a>
      <a href="${ficha}#historico">Consultar histórico</a>
      <a href="${fila}">Voltar à fila</a>
    </nav></article>`)
  return new Response(String(await corpo),{status,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'private, no-store'}})
}
