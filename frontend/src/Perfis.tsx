import {EspacoPublicidade} from './EspacoPublicidade'
import {MesmoPonto} from './MesmoPonto'
import {Segmento} from './Segmento'
import { registros } from './carteira'
import { Marcar } from "./Favoritos"
import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import type { Carteira } from './tiposCarteira'
import { data, fundoUrl } from './Catalogo'
import { useApi } from './api'
import { Mapa, Estado, type Item } from './MapaSobDemanda'

import {evolucao} from './evolucao'
const GraficoInformes=lazy(()=>import('./GraficoInformes').catch(()=>({
  default:()=> <p role="alert">Gráfico indisponível. Consulte a tabela abaixo ou <button onClick={()=>location.reload()}>recarregue a página</button>.</p>
})))
type Registro={id:string,descricao:string,endereco:string,tipo:string,area_m2:number|null,lat:number|null,lon:number|null}
export type Perfil=Pick<Carteira,'nome'|'cnpj'|'ticker'|'segmento'|'referencia'|'historico'|'total_imoveis'|'area_total'|'total_tipos'> & {
  administrador:string,isin:string|null,bolsa:string,carteira:Registro[]
}
const area=(valor:number|null)=>valor==null?'Não informada':valor.toLocaleString('pt-BR')+' m²'
function Voltar({destino}:{destino:string}){
  const navegar=useNavigate()
  return <button className="voltar" onClick={()=>window.history.state?.idx ? navegar(-1) : navegar(destino)}>← Voltar</button>
}
export function Detalhe(){
  const {id}=useParams()
  const r=useApi<Item>('/v1/imoveis/'+encodeURIComponent(id!))
  useEffect(()=>{
    if(r.data) document.title=(r.data.nome || 'Imóvel')+' · '+(r.data.ticker || r.data.cnpj)+' · Mapa FIIs'
  },[r.data])
  const i=r.data
  if(!i)return <><Voltar destino="/"/><Estado erro={r.error} retry={r.retry}/></>
  const localizado=i.lat!=null && i.lon!=null
  return <div className={'grade detalhe'+(localizado?'':' semCoord')}>
    <link rel="canonical" href={'https://mapafiis.com/imovel/'+encodeURIComponent(i.id)}/>
    <section key={i.id}>
      <Marcar item={i}/><Voltar destino="/"/><small>Registro da CVM · {data(i.referencia)}</small>
      <h1>{i.nome || 'Sem nome informado'}</h1>
      <p>{i.endereco || 'Endereço ausente'}</p>
      <dl>
        <dt>Tipo de imóvel</dt><dd>{i.tipo || 'Não informado'}</dd>
        <dt>Área declarada</dt><dd>{area(i.area)}</dd>
        <dt>Precisão da localização</dt><dd>{localizado ? i.precisao || 'Não informada' : 'Sem coordenadas disponíveis'}</dd>
        {localizado && <><dt>Latitude e longitude</dt><dd>{i.lat}, {i.lon}</dd></>}
      </dl>
      {i.qualidade && <p>{i.qualidade}</p>}
      <h2>Fundo declarante</h2>
      <Link className="declarante" to={fundoUrl(i)}><Segmento nome={i.segmento}/><div><b>{i.ticker || i.cnpj}</b>
        <div>{i.fundo}</div><div>{i.segmento || 'Segmento não informado'} · {i.cnpj}</div><span>Ver carteira →</span></div></Link>
      {localizado ? <MesmoPonto origem={i}/> : <p>Sem coordenadas, não é possível consultar outros registros neste ponto.</p>}
    </section>
    {localizado && <Mapa itens={[i]}/>}
  </div>
}

function localizado(i:Registro){return i.lat!=null && i.lon!=null}

export function FundoView(){
  const {id}=useParams()
  const r=useApi<Perfil>('/v1/fundos/'+encodeURIComponent(id!)+'?incluir=carteira')
  const [p,set]=useSearchParams()
  useEffect(()=>{
    if(r.data) document.title=[r.data.ticker,r.data.nome,'Mapa FIIs'].filter(Boolean).join(' · ')
  },[r.data])
  const busca=p.get('imovel') || ''
  if(!r.data)return <><Voltar destino="/fundos"/><Estado erro={r.error} retry={r.retry}/></>
  const f=r.data
  const modo=p.get('localizacao')
  const filtro=modo==='com' || modo==='sem' ? modo : ''
  function filtrar(campo:string,valor:string){
    const parametros=new URLSearchParams(p)
    if(valor) parametros.set(campo,valor)
    else parametros.delete(campo)
    set(parametros,{replace:true})
  }
  const termo=busca.trim().toLowerCase()
  const encontrados=f.carteira.filter(i=>!termo || [i.descricao,i.endereco].some(v=>v?.toLowerCase().includes(termo)))
  const com=encontrados.filter(localizado)
  const imoveis=filtro==='com'?com:filtro==='sem'?encontrados.filter(i=>!localizado(i)):encontrados
  const pontos=registros(f,filtro==='sem'?[]:com)
  const locais=new Set(pontos.map(i=>i.lat+','+i.lon)).size
  const localizados=f.carteira.filter(localizado).length
  return <div className="pagina"><div className="conteudo">
    <link rel="canonical" href={'https://mapafiis.com'+fundoUrl(f)}/>
    <Marcar item={f}/><Voltar destino="/fundos"/> <Link className="compararLink" to={"/comparar?f="+encodeURIComponent(f.cnpj)}>Comparar →</Link>
    <div className="identidade">{f.ticker && <b>{f.ticker}</b>}<span>{f.segmento}</span> · CVM {data(f.referencia)}</div>
    <h1>{f.nome}</h1>
    <div className="cadastro"><span>{f.cnpj}</span>{f.isin && <span>ISIN {f.isin}</span>}<span>Administrador · {f.administrador || 'Não informado'}</span></div>
    <dl className="numeros">
      <div><dt>Registros</dt><dd>{f.total_imoveis}</dd></div>
      <div><dt>Com localização</dt><dd>{localizados}</dd></div>
      <div><dt>Tipos de imóvel</dt><dd>{f.total_tipos}</dd></div>
      <div><dt>Área declarada</dt><dd>{area(f.area_total)}</dd></div>
    </dl>
    <p>Área sem ponderação por participação. Valores atípicos podem distorcer a soma.</p>
    <EspacoPublicidade posicao="fundo"/>
    <div className="paineis">
      <div className="bloco"><h2>Carteira imobiliária</h2>
        <input type="search" aria-label="Buscar imóvel na carteira" placeholder="Buscar imóvel ou endereço" value={busca} onChange={e=>filtrar('imovel',e.target.value)}/>
        <div className="filtroLocal">
          <select aria-label="Filtrar por localização" value={filtro} onChange={e=>filtrar('localizacao',e.target.value)}>
            <option value="">Todos ({encontrados.length})</option>
            <option value="com">Com localização ({com.length})</option>
            <option value="sem">Sem localização ({encontrados.length-com.length})</option>
          </select>
          <span role="status">{imoveis.length} {imoveis.length===1?'registro':'registros'}</span>
        </div>
        <div className="ativos">
          {imoveis.map(i=><Link key={i.id} to={'/imovel/'+i.id}><b>{i.descricao || 'Sem nome informado'} →</b>
            <span>{i.endereco || 'Endereço ausente'}</span>
            <span>{i.tipo} · {area(i.area_m2)}{i.lat==null || i.lon==null?' · Sem localização':''}</span></Link>)}
          {!imoveis.length && <p>{filtro && encontrados.length?'Nenhum registro neste filtro. Selecione Todos para ver a lista.':termo?'Nenhum imóvel corresponde à busca.':'Informe sem registros imobiliários.'}</p>}
        </div>
      </div>
      <div className="bloco"><h2>Distribuição dos imóveis</h2>
        {imoveis.length>0 && <div className="coberturaFundo" role="status">
          <strong>{pontos.length} de {imoveis.length} no mapa</strong>
          <span>{locais} {locais===1?'ponto distinto':'pontos distintos'}</span>
          <progress aria-label="Cobertura dos registros exibidos" value={pontos.length} max={imoveis.length}/>
        </div>}
        {pontos.length ? <Mapa key={busca} itens={pontos}/> :
          <p>{!imoveis.length?'Nenhum registro para exibir no mapa.':'Os registros exibidos ainda não têm coordenadas confirmadas.'}</p>}
        <p className="notaMapa">{locais<pontos.length && 'Mais de um registro compartilha a mesma coordenada. '}
          <Link to="/metodologia">Como ler o mapa →</Link>
        </p>
      </div>
    </div>
    <div className="bloco serie"><h2>Evolução da carteira imobiliária</h2>
      <Historico key={f.cnpj} historico={f.historico}/>
    </div>
  </div></div>
}

function Historico({historico}:{historico:Perfil['historico']}){
  const [limite,selecionar]=useState(12)
  const [porArea,alternar]=useState(false)
  const {informes,inicio,fim,diferenca}=evolucao(historico,limite,porArea)
  if(!fim)return <p>Histórico indisponível.</p>
  const unidade=porArea?' m²':''
  const valor=(h:typeof inicio)=>h.valor==null?'—':h.valor.toLocaleString('pt-BR')+unidade+(h.parcial?' (parcial)':'')
  return <>
    <div className="controleSerie">
      <select aria-label="Indicador histórico" value={porArea?'area':'registros'} onChange={e=>alternar(e.target.value==='area')}>
        <option value="registros">Registros de imóveis</option><option value="area">Área declarada (m²)</option>
      </select>
      <select aria-label="Período do histórico" value={limite} onChange={e=>selecionar(Number(e.target.value))}>
        <option value="4">Últimos 4 informes</option><option value="12">Últimos 12 informes</option><option value="0">Todos os informes</option>
      </select>
    </div>
    <dl className="resumoSerie" aria-live="polite">
      {informes.length>1 && <div><dt>{data(inicio.data_referencia)}</dt><dd>{valor(inicio)}</dd></div>}
      <div><dt>{data(fim.data_referencia)}</dt><dd>{valor(fim)}</dd></div>
      {informes.length>1 && <div><dt>Variação no período</dt><dd>{diferenca==null?'—':diferenca.toLocaleString('pt-BR',{signDisplay:'exceptZero'})+unidade}</dd></div>}
    </dl>
    {porArea && <p>A soma considera apenas registros com área. Se faltar área no primeiro ou no último informe, a variação fica indisponível.</p>}
    {informes.some(h=>h.valor!=null)
      ? <Suspense fallback={<p>Carregando gráfico…</p>}><GraficoInformes informes={informes} area={porArea}/></Suspense>
      : <p>Sem área informada neste período.</p>}
    <p>Cada posição representa um informe disponível. Os intervalos entre datas podem variar.</p>
        <table className="serie-fii">
          <thead><tr><th>Referência</th><th>Rev.</th><th>Registros</th><th>Com área</th><th>Área (m²)</th></tr></thead>
          <tbody>{informes.map(h=><tr key={h.data_referencia}>
            <td>{data(h.data_referencia)}</td><td>{h.revisao}</td><td>{h.total_imoveis}</td><td>{h.com_area}</td>
            <td>{(h.com_area?h.area_total:null)?.toLocaleString('pt-BR',{maximumFractionDigits:3}) ?? '—'}</td>
          </tr>)}</tbody>
        </table>
        <p>Última revisão de cada informe disponível. Zero indica informe sem registros imobiliários. O traço indica área indisponível. Períodos sem informe ficam fora da série.</p>
  </>
}
