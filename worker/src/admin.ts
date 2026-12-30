import {cabecalho, estiloCabecalho} from './cabecalho'
import {indicadores} from './indicadores'
import { createRemoteJWKSet, jwtVerify, type JWTVerifyGetKey } from 'jose'
import { html } from 'hono/html'

export const issuer = 'https://mapafiis.cloudflareaccess.com'
const keys = createRemoteJWKSet(new URL('/cdn-cgi/access/certs', issuer))

export async function identity(token?:string, secret?:string, jwks:JWTVerifyGetKey=keys) {
  if (!secret || !token) return null
  try {
    const {aud,email}=JSON.parse(secret)
    if(typeof aud!=='string' || !aud || typeof email!=='string' || !email) return null
    const {payload}=await jwtVerify(token,jwks,{
      issuer,audience:aud,algorithms:['RS256'],requiredClaims:['exp','sub','email']
    })
    return payload.type==='app' && typeof payload.email==='string'
      && payload.email.toLowerCase()===email.toLowerCase() ? payload.sub : null
  } catch {
    return null
  }
}

const limiteDiario=1500
const maximoPorLote=100

export async function status(servico?:Fetcher) {
  const {publicado,fundos,com_ativos,enderecos,registros,historico,invalidos,localizados,pendentes,falhas,sem_area,repeticoes,compartilhados,top3_pct,periodos_sem_imoveis}=
    await indicadores(servico,'indicadores')
  if(sem_area>registros || repeticoes>registros || compartilhados>enderecos || periodos_sem_imoveis>historico)
    throw Error('Contagens inconsistentes')
  if(!servico)throw Error('Origem ausente')
  const resposta=await servico.fetch('http://localhost:8789/reservas',
    {redirect:'manual',signal:AbortSignal.timeout(4000)})
  if(resposta.status!==200)throw Error('Reservas indisponíveis')
  const {reservas,rotinas}=await resposta.json<{reservas:number,rotinas?:Record<string,unknown>}>()
  const agora=Date.now()/1000
  function horario(valor:unknown, futuro=false){
    if(typeof valor!=='number'||!Number.isSafeInteger(valor)||valor<=0||valor>=253402300800||
        (futuro?valor<=agora:valor>agora)) return null
    return new Date(valor*1000).toISOString()
  }
  const agenda={
    geo:horario(rotinas?.geo),backup:horario(rotinas?.backup),
    geoEstado:rotinas?.geoEstado==='erro'?'erro':'ok',
    backupEstado:rotinas?.backupEstado==='erro'?'erro':'ok',
    proximoGeo:horario(rotinas?.proximoGeo,true),
    proximoBackup:horario(rotinas?.proximoBackup,true)
  }
  // Aceitar o contador histórico durante o dia da redução, sem liberar saldo extra.
  if(!Number.isSafeInteger(reservas)||reservas<0||reservas>3000)
    throw Error('Reservas inválidas')
  const restantes=Math.max(0,limiteDiario-reservas)
  return {publicado,fundos,com_ativos,enderecos,registros,historico,invalidos,localizados,pendentes,falhas,sem_area,repeticoes,compartilhados,top3_pct,periodos_sem_imoveis,reservas,
    agenda,limiteDiario,restantes,proximoLote:Math.min(restantes,maximoPorLote)}
}

export function painel(d:Awaited<ReturnType<typeof status>>) {
  const numero=(n:number)=>n.toLocaleString('pt-BR')
  const card=(label:string,value:number,path:string)=>html`<article>
    <svg aria-hidden="true" viewBox="0 0 24 24"><path d="${path}"/></svg>
    ${label}<strong>${numero(value)}</strong></article>`
  const linha=(label:string,value:number)=>html`<div class="linha">${label}<b>${numero(value)}</b></div>`
  const cobertura=(label:string,n:number)=>html`<div class="medida">
    <div class="linha"><span>${label}</span><b>${(n/d.registros).toLocaleString('pt-BR',{style:'percent',maximumFractionDigits:2})}</b></div>
    <progress aria-label="${label}" value="${n}" max="${d.registros}"></progress>
    <p>${numero(n)} de ${numero(d.registros)} registros</p></div>`
  const brasilia=new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'medium'})
  const evento=(iso:string|null,estado:string)=>iso?html`
    <time datetime="${iso}">${brasilia.format(new Date(iso)).replace(',','')}</time>
    <span class="${estado}">${estado==='ok'?'OK ✅':estado==='erro'?'Falha ❌':'Pendente ⏱️'}</span>`
    :html`<span>${estado==='pendente'?'Sem previsão confirmada':'Sem registro'}</span>`
  const rotina=(nome:string,ultimo:string|null,estado:string,proximo:string|null)=>html`
    <section class="agenda"><h2>${nome}</h2>
      <dl><dt>Último processamento</dt><dd>${evento(ultimo,estado)}</dd>
      <dt>Próximo processamento</dt><dd>${evento(proximo,'pendente')}</dd></dl>
    </section>`
  const usadas=Math.min(d.reservas,d.limiteDiario)
  const percentual=100*usadas/d.limiteDiario
  return html`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Administração · Mapa FIIs</title><style>
    *{box-sizing:border-box}
    body{margin:0;font:15px/1.5 system-ui;color:#10203b;background:#f5f8fa;--verde:#00694f;--borda:1px solid #dce4eb}
    nav,.titulo,.linha{display:flex;align-items:center;gap:20px}
    a{text-decoration:none;color:var(--verde);font-weight:600}
    a:hover{text-decoration:underline}
    nav a:focus,nav a:hover{background:#dcf8ee;color:#006249;border-radius:8px}
    .layout{display:grid;grid-template-columns:220px 1fr}
    nav{background:white;border-right:var(--borda);padding:32px 16px;flex-direction:column;align-items:stretch;gap:6px;min-height:calc(100vh - 68px)}
    nav a{display:flex;gap:9px;align-items:center;min-height:44px;padding:12px;color:#33445d}
    nav svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
    .layout:not(:has(section:target)) nav a[href="#inicio"],
    .layout:has(#geo:target) nav a[href="#geo"],
    .layout:has(#qualidade:target) nav a[href="#qualidade"],
    .layout:has(#cvm:target) nav a[href="#cvm"]{background:#dcf8ee;color:#006249;border-radius:8px}
    section:target{outline:2px solid var(--verde);scroll-margin:16px}
    main{width:94%;max-width:1200px;margin:30px auto}
    .titulo,.linha{justify-content:space-between}
    h1,h2,p{margin:0}h1{font-size:clamp(23px,3vw,32px);letter-spacing:-.8px}
    h2{font-size:20px;margin-bottom:12px}
    p{color:#526378;font-size:14px;margin:8px 0}
    .botao{display:inline-block;padding:9px 16px;border:1px solid #bad2cb;border-radius:9px;background:white}
    .principal{background:var(--verde);color:white;margin:12px 0}
    .grade,.resumo{display:grid;gap:16px;margin-top:22px}
    .resumo{grid-template-columns:repeat(4,1fr)}
    .rotinas{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:20px}
    .rotinas .agenda{padding:18px 22px}
    .agenda h2{margin:0;font-size:18px}
    .agenda dl{margin:0}
    .agenda dt{font-size:13px;color:#526378;margin-top:10px}
    .agenda dd{display:flex;align-items:center;justify-content:space-between;gap:4px;flex-wrap:wrap;margin:2px 0 0;font-variant-numeric:tabular-nums;font-weight:600}
    .agenda dd span{font-size:13px;padding:3px 8px;border-radius:8px;background:#eef3f8;color:#435872}
    .agenda .ok{background:#def8ef;color:#00694f}
    .agenda .erro{background:#ffe8e5;color:#982912}
    @media(max-width:720px){.rotinas{grid-template-columns:1fr}.rotinas .agenda{padding:14px}}
    article,section{background:white;border:var(--borda);border-radius:15px;padding:22px;box-shadow:0 2px 4px #10203b05}
    article{display:flex;flex-direction:column;font-weight:550;color:#42546e}
    article svg{display:block;width:40px;padding:9px;background:#def8ef;stroke:var(--verde);fill:none;stroke-width:1.7;border-radius:11px;margin-bottom:10px}
    article:nth-child(2) svg{background:#e5f1ff;stroke:#1766c1}
    article:last-child svg{background:#fff2d8;stroke:#a65304}
    article strong{margin-top:auto}strong{display:block;font-size:30px;color:#10203b}
    .linha{padding:11px 0;border-bottom:var(--borda)}
    .linha b{font-size:18px}
    .medida .linha{padding:0;border:0}
    .medida b{color:var(--verde)}
    .medida progress{display:block;width:100%;height:13px;margin-top:5px;accent-color:var(--verde)}
    .medida p{margin:3px 0 16px}
    .atalhos{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
    .atalhos a{background:#eaf5f2;padding:8px 10px;border-radius:8px;font-size:14px}
    .nota{padding:12px;background:#f0f5fa;border-radius:10px}
    .linha b{white-space:nowrap}
    #qualidade,#cvm{scroll-margin:16px}
    #geo{text-align:center;--cor:${d.restantes?'#008565':'#b14814'}}
    .arco{width:200px;height:100px;position:relative;overflow:hidden;margin:22px auto 10px}
    .arco:before{content:"";display:block;height:200px;border-radius:50%;background:conic-gradient(from 270deg,var(--cor) ${percentual*1.8}deg,#e6edf1 0);mask:radial-gradient(circle,transparent 54%,black 55%)}
    .arco strong{position:absolute;bottom:0;width:100%;color:var(--cor)}
    #cota{position:absolute;width:1px;height:1px;clip-path:inset(50%)}
    #geo b{display:block;margin:12px 0 4px;color:var(--cor)}
    @media(max-width:1050px){
      .layout{display:block}nav{min-height:auto;flex-direction:row;flex-wrap:wrap;padding:6px 3%;border-bottom:var(--borda)}
      nav a{padding:7px}article,section{padding:16px}}
    @media(max-width:730px){
      .resumo{grid-template-columns:1fr 1fr;gap:10px}.grade{grid-template-columns:1fr}
      main{margin:18px auto}nav,article{font-size:14px}
      .titulo{flex-wrap:wrap;gap:8px}.botao{padding:8px 10px}}
    ${estiloCabecalho}</style></head><body>${cabecalho}
    <div class="layout"><nav aria-label="Administração">
      <a href="#inicio"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/></svg>Visão geral</a><a href="/admin/enderecos"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0"/></svg>Endereços</a>
      <a href="#geo"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M2 17a10 10 0 1 1 20 0M12 16l5-6M4 19h16"/></svg>Geoapify</a><a href="#qualidade"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 12l3 3 5-6"/></svg>Qualidade</a><a href="#cvm"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M5 3h10l4 4v14H5zM14 3v6h5M9 12h6M9 16h6"/></svg>Dados da CVM</a>
    </nav><main id="inicio">
    <div class="titulo"><h1>Painel administrativo</h1><a class="botao" href="/admin">↻ Atualizar</a></div>
    <p>Última publicação da CVM em ${d.publicado.slice(0,10).split('-').reverse().join('/')} às ${d.publicado.slice(11,16)} UTC</p>
    <div class="resumo">
    ${card('Fundos',d.fundos,'M2 21h20M5 21V4h10v17m0-12h5v12M8 8h4m-4 4h4m-4 4h4')}
    ${card('Fundos com ativos',d.com_ativos,'M3 21V11h4v10zm7 0V6h4v15zm7 0V2h4v19z')}
    ${card('Endereços',d.enderecos,'M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0')}
    ${card('Registros com endereço inválido',d.invalidos,'M12 3 2 21h20ZM12 9v5m0 2v2')}
    </div>
    <div class="rotinas">
      ${rotina('Geoapify',d.agenda.geo,d.agenda.geoEstado,d.agenda.proximoGeo)}
      ${rotina('Backup',d.agenda.backup,d.agenda.backupEstado,d.agenda.proximoBackup)}
    </div>
    <p>Horários de Brasília · Use Atualizar para consultar o estado das rotinas.</p>
    <div class="grade">
    <section><h2>Revisão de endereços</h2>
    ${cobertura('Registros localizados',d.localizados)}
    ${linha('Registros sem coordenadas',d.registros-d.localizados)}
    ${linha('Endereços únicos sem coordenadas',d.pendentes)}
    <p>Uma chave de localização pode reunir várias unidades. Registros sem chave ficam fora da fila.</p>
    <a class="botao principal" href="/admin/enderecos?filtro=Pendentes">Revisar pendências →</a>
    <div class="atalhos">
      <a href="/admin/enderecos?filtro=Com+alertas">Com alertas</a>
      <a href="/admin/enderecos?filtro=Falhas">Falhas técnicas</a>
      <a href="/admin/enderecos?filtro=Sem+confirma%C3%A7%C3%A3o">Sem confirmação</a>
      <a href="/admin/enderecos?filtro=V%C3%A1rios+registros">Vários registros</a>
    </div></section>
    <section id="geo"><h2>Limite diário da Geoapify</h2>
    <div class="arco" aria-hidden="true"><strong>${Math.floor(percentual)}%</strong></div>
    <label for="cota">${numero(d.reservas)} de ${numero(d.limiteDiario)} reservas usadas hoje (UTC)</label>
    <progress id="cota" max="${d.limiteDiario}" value="${usadas}"></progress>
    ${d.restantes?html`<b>${numero(d.restantes)} ${d.restantes===1?'reserva disponível':'reservas disponíveis'} no projeto.</b>
    Lotes de até ${d.proximoLote} ${d.proximoLote===1?'consulta':'consultas'}.`:
    html`<b>Limite diário atingido. Novas reservas ficam bloqueadas até 00h UTC.</b>`}
    <p>A cota é renovada à 00h UTC. Consultas interrompidas podem consumir reservas.</p>
    <p>A rotina diária para quando esgota a fila elegível ou a cota. O contador do projeto não inclui o uso da chave por outros aplicativos.</p>
    </section></div>
    <div class="grade"><section id="qualidade"><h2>Qualidade dos registros</h2>
    ${cobertura('Com área declarada',d.registros-d.sem_area)}
    ${linha('Registros sem área',d.sem_area)}
    ${linha('Repetições de fundo, nome e endereço',d.repeticoes)}
    ${linha('Endereços declarados por vários fundos',d.compartilhados)}
    <p>Os alertas podem se sobrepor. Repetições podem corresponder a unidades distintas.</p></section>
    <section id="cvm"><h2>Dados da CVM</h2>
    ${linha('Períodos por fundo somados',d.historico)}
    ${linha('Períodos sem imóveis',d.periodos_sem_imoveis)}
    ${linha('Cargas com erro',d.falhas)}
    <p class="nota">Os três maiores registros de área representam <b>${d.top3_pct.toLocaleString('pt-BR')}%</b> da área declarada. Valores atípicos podem distorcer a soma.</p></section></div>
    </main></div></body></html>`
}
