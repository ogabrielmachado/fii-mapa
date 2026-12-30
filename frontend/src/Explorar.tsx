import {descricoes,titulos} from './metadados'
import {Institucional, paginas, rotas, fonteCvm} from './Institucional'
import {EspacoPublicidade} from './EspacoPublicidade'
import {Segmento} from './Segmento'
import MinhaCarteira from "./MinhaCarteira"
import { Favoritos, Marcar, Salvos } from "./Favoritos"
import Comparar from "./Comparar"
import {useMemo, useState, useEffect, useRef, useSyncExternalStore} from 'react'
import {Link, NavLink, Route, Routes, useLocation, useSearchParams} from 'react-router-dom'
import {useApi, useLocalizados} from './api'
import Catalogo, {data, fundoUrl} from './Catalogo'
import {FundoView, Detalhe} from './Perfis'
import {Mapa, Estado, type Item} from './MapaSobDemanda'
import './explorar.css'

const secoes = [
  ['/', 'Explorar', 'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16M15 5v16'],
  ['/fundos', 'Fundos', 'M2 21h20M5 21V3h10v18m0-13h5v13M9 7h2m-2 4h2m-2 4h2'],
  ['/comparar', 'Comparar', 'M4 20V9h5v11zM15 20V4h5v16z'],
  ['/carteira', 'Minha carteira', 'M20 7H5a2 2 0 0 1 0-4h13v4M3 5v14a2 2 0 0 0 2 2h15v-5m0-5V7m1 4h-5a2.5 2.5 0 0 0 0 5h5z'],
  ['/salvos', 'Salvos', 'M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-7-5z'],
] as const

const recortes = [
  ['Belo Horizonte', '-44.08,-20.09,-43.8,-19.76'],
  ['Curitiba', '-49.4,-25.62,-49.16,-25.31'],
  ['Fortaleza', '-38.65,-3.9,-38.38,-3.68'],
  ['Rio de Janeiro', '-43.8,-23.1,-43.02,-22.72'],
  ['Salvador', '-38.56,-13.04,-38.29,-12.79'],
  ['São Paulo', '-46.85,-23.8,-46.36,-23.36'],
] as const

const estreita=window.matchMedia('(max-width:740px)')
function acompanharTela(atualizar:()=>void){
  estreita.addEventListener('change',atualizar)
  return ()=>estreita.removeEventListener('change',atualizar)
}
function Busca(){
  const celular=useSyncExternalStore(acompanharTela,()=>estreita.matches)
  const [p,set]=useSearchParams()
  const [foco,focar]=useState<Item>()
  const [mapa,mostrar]=useState(false)
  const origem=useRef<HTMLButtonElement | null>(null)
  const [teclado,usarTeclado]=useState(false)
  const troca=useRef<HTMLButtonElement>(null)
  useEffect(()=>{
    if(!celular || !origem.current) return
    if(mapa) troca.current?.focus({preventScroll:true})
    else {
      origem.current.focus({preventScroll:true})
      origem.current=null
    }
  },[celular,mapa])
  const [todas,alternar]=useState(false)
  const filtro=new URLSearchParams({localizados:'1'})
  for(const campo of ['q','ticker','tipo']){
    const valor=p.get(campo)
    if(valor) filtro.set(campo,valor)
  }
  const geral=useLocalizados<Item>(todas ? filtro.toString() : '',true)
  function mudar(k:string,v:string){
    focar(undefined)
    const n=new URLSearchParams(p)
    if(v)n.set(k,v);else n.delete(k)
    if(k==='localizados' && !v)n.delete('bbox')
    if(k!=='pagina')n.delete('pagina')
    set(n,{replace:true})
  }
  const area=p.get("bbox") || ""
  const visiveis=useMemo(()=>{
    const todos=geral.resumo?.pontos??geral.itens
    if(!area) return todos
    const [oeste,sul,leste,norte]=area.split(',').map(Number)
    return todos?.filter(i=>i.lon!>=oeste && i.lon!<=leste && i.lat!>=sul && i.lat!<=norte)
  },[area,geral.itens,geral.resumo])
  const manual=!!area && !recortes.some(([,valor])=>valor===area)
  const pagina=Number(p.get('pagina')||1)
  const lista=useApi<{itens:Item[],mais:boolean}>('/v1/imoveis?'+p)
  const tipos=useApi<{tipo:string}[]>('/v1/tipos')
  return <><div className={'grade '+(mapa?'vermapa':'')}>
    <div className="filtros">
      <label className="pesquisa"><svg aria-hidden="true" viewBox="0 0 24 24"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
        <input type="search" maxLength={80} aria-label="Pesquisar" placeholder={celular?'Ticker, imóvel ou endereço':'Ticker, imóvel, fundo ou endereço'} value={p.get('q')||''} onChange={e=>mudar('q',e.target.value)}/>
      </label>
        <select aria-label="Tipo" value={p.get('tipo')||''} onChange={e=>mudar('tipo',e.target.value)}><option value="">Todos os tipos</option>{tipos.data?.map(t=><option key={t.tipo}>{t.tipo}</option>)}</select>
        <select aria-label="Área do mapa" aria-describedby="explicaArea" value={area} onChange={e=>mudar('bbox',e.target.value)}>
          <option value="">Sem recorte</option>
          {manual && <option value={area}>Recorte personalizado</option>}
          {recortes.map(([nome,valor])=><option key={nome} value={valor}>{nome} e entorno</option>)}
        </select>
        <button aria-pressed={p.has('bbox') || p.get('localizados')==='1'} onClick={()=>mudar('localizados',p.has('bbox') || p.get('localizados')==='1'?'':'1')}>Com localização</button>
      <button className="limpar" onClick={()=>{focar(undefined);set({})}}>Limpar filtros</button>
    </div>
    <button ref={troca} className="alternar" onClick={()=>{focar(undefined);mostrar(!mapa)}}>{mapa?'Ver lista':'Ver mapa'}</button>
    <section key={p.toString()}>
      <div className="linha topo"><h1>Explorar imóveis</h1><span>{'Página '+pagina}</span></div>
      <div id="explicaArea">Recortes aproximados, sem limites municipais.</div>
      {p.get('ticker') && <button aria-label={'Remover filtro do fundo '+p.get('ticker')} onClick={()=>mudar('ticker','')}>{p.get('ticker')} ×</button>}
      {!lista.data && <Estado erro={lista.error} retry={lista.retry}/>}
      {lista.data?.itens.map(i=><article className="registro" key={i.id} data-ativo={foco===i}><Marcar item={i}/>
        <div className="cabecalhoRegistro"><Segmento nome={i.segmento}/>
        <div><Link to={'/imovel/'+i.id}><strong>{i.nome || 'Sem nome informado'}</strong></Link>
        <Link className="ticker" to={fundoUrl(i)}>{i.ticker || i.cnpj}</Link> <span title="Segmento do fundo">{i.segmento}</span></div></div>
        <p className="enderecoRegistro"><svg width="16" height="16" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 22S4 14 4 9a8 8 0 0 1 16 0c0 5-8 13-8 13Z"/><circle cx="12" cy="9" r="3"/></svg>
        {i.endereco || 'Endereço ausente'}</p>
        <footer><span>CVM · {data(i.referencia)}{i.area!=null && i.area>0 && <b>{i.area.toLocaleString('pt-BR')} m² declarados</b>}</span>
          {i.lat!=null && i.lon!=null ?
            <button onClick={e=>{
              origem.current=e.currentTarget
              usarTeclado(e.detail===0)
              focar(i)
              mostrar(true)
            }}>Localizar · {i.precisao || 'Mapa'}</button>
            : <span>Localização pendente</span>}
        </footer>
        {i.qualidade && <div>{i.qualidade}</div>}
      </article>)}
      {(lista.data?.itens.length===0) && <p>Nenhum resultado para estes filtros.</p>}
      <div className="linha"><button disabled={pagina<=1} onClick={()=>mudar('pagina',String(pagina-1))}>Anterior</button><button disabled={!lista.data?.mais} onClick={()=>mudar('pagina',String(pagina+1))}>Próxima</button></div>
    </section>
    {(!celular || mapa) && <Mapa foco={foco} teclado={teclado} limpar={(retornar)=>{
      focar(undefined)
      if(retornar) (celular ? troca.current : origem.current)?.focus({preventScroll:true})
    }} itens={(todas?visiveis:lista.data?.itens) || []} nav={{
      filtro:filtro.toString(),carga:geral.resumo?.carga,todas,alternar:()=>{focar(undefined);alternar(!todas)},lidos:geral.lidos,falha:todas?geral.erro:undefined,repetir:geral.repetir,
      pagina,mais:!!lista.data?.mais,ir:n=>mudar('pagina',String(n)),bbox:p.get('bbox'),mudar:v=>mudar('bbox',v),
      carregando:todas?!geral.resumo && !geral.itens && !geral.erro:lista.loading,erro:todas?!!geral.erro:lista.error
    }}/>}
  </div>
  {!!lista.data?.itens.length && !celular && <EspacoPublicidade posicao="explorar"/>}</>
}
export default function Explorar(){
  const {pathname}=useLocation()
  const principal=useRef<HTMLElement>(null)
  const anterior=useRef(pathname)
  const rota=rotas.find(r=>pathname==='/'+r || pathname==='/'+r+'/')
  const chave=pathname.split('/')[1]
  const titulo=rota ? paginas[rota][1] : titulos[chave] || 'Página indisponível'
  const descricao=rota ? paginas[rota][2] : descricoes[chave] || 'Consulte informações de fundos imobiliários no Mapa FIIs.'
  const canonica=rota ? '/'+rota : ['/', '/fundos', '/comparar'].find(r=>pathname===r || pathname===r+'/')
  useEffect(()=>{
    document.title=titulo+' · Mapa FIIs'
    document.querySelector('meta[name="description"]')?.setAttribute('content',descricao)
    if(anterior.current!==pathname)principal.current?.focus({preventScroll:true})
    anterior.current=pathname
  },[pathname,titulo,descricao])
  return <Favoritos><div className="atlas">
    <a className="pular" href="#principal" onClick={e=>{e.preventDefault();principal.current?.focus()}}>Pular para o conteúdo</a>
    <header><Link to="/" className="marca"><svg width="38" height="34" viewBox="0 0 40 34" aria-hidden="true">
      <path fill="#00966d" d="M0 10 10 4v24L0 34zM20 8 31 1v25l-11 6z"/>
      <path fill="#00664e" d="M10 4 20 8v24l-10-4zM31 1l9 5v24l-9-4z"/>
      <path fill="white" d="M16 16l11-6v18l-7 4-4-2z"/>
      <path stroke="#00966d" strokeWidth="2" d="M19 17v3m4-5v3m-4 4v3m4-5v3"/>
    </svg>Mapa FIIs</Link>
    <nav aria-label="Principal">
      {secoes.map(([rota,nome,icone])=><NavLink key={rota} to={rota}>
        <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true"><path d={icone}/></svg>
        {nome}
      </NavLink>)}
    </nav>
    <div className="linksInfo"><NavLink to="/sobre">Sobre</NavLink><a href={fonteCvm}>CVM</a></div></header>
    {canonica && <link rel="canonical" href={'https://mapafiis.com'+canonica}/>}
    <main id="principal" aria-label={titulo} ref={principal} tabIndex={-1}>
    <Routes>
      {rotas.map(r=><Route key={r} path={'/'+r} element={<Institucional pagina={r}/>}/>)}
      <Route path="/carteira" element={<MinhaCarteira/>}/><Route path="/comparar" element={<Comparar/>}/><Route path="/salvos" element={<Salvos/>}/><Route path="/fundo/:id" element={<FundoView/>}/><Route path="/fundos" element={<Catalogo/>}/><Route path="/imovel/:id" element={<Detalhe/>}/><Route path="/" element={<Busca/>}/><Route path="*" element={<p>Página indisponível</p>}/></Routes>
  </main></div></Favoritos>
}
