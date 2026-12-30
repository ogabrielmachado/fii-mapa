import {Fragment} from 'react'
import {EspacoPublicidade} from './EspacoPublicidade'
import {Segmento, RotuloSegmento} from './Segmento'
import { Marcar } from "./Favoritos"
import { Link, useSearchParams } from 'react-router-dom'
import { useApi } from './api'

export type Fundo = {nome:string, ticker:string|null, cnpj:string, segmento:string, referencia:string, bolsa:string}
export const fundoUrl = (i:Pick<Fundo,'cnpj'|'ticker'>) => '/fundo/'+encodeURIComponent(i.ticker || i.cnpj)
export const data = (s:string) => s.split('-').reverse().join('/')

export default function Catalogo(){
  const [p,set]=useSearchParams()
  const q=p.get('q') || ''
  const segmento=p.get('segmento') || ''
  const ordem=p.get('ordem') || 'ticker'
  const r=useApi<Fundo[]>('/v1/fundos?'+new URLSearchParams({q}))
  const segmentos=[...new Set(r.data?.map(f=>f.segmento).filter(Boolean))].sort()
  const valor=(f:Fundo)=>ordem==='nome'?f.nome:ordem==='segmento'?f.segmento:f.ticker || f.cnpj
  const lista=r.data?.filter(f=>!segmento || f.segmento===segmento)
    .sort((a,b)=>valor(a).localeCompare(valor(b),'pt-BR'))
  function mudar(chave:string,v:string){
    const prox=new URLSearchParams(p)
    if(chave==='q')prox.delete('segmento')
    if(v)prox.set(chave,v)
    else prox.delete(chave)
    set(prox,{replace:true})
  }
  return <div className="pagina"><div className="conteudo">
    <small>Catálogo · CVM</small><h1>Buscar fundos</h1>
    <div className="buscaFundos">
      <input type="search" aria-label="Pesquisar fundos" placeholder="Ticker, CNPJ ou nome do fundo" maxLength={80} value={q} onChange={e=>mudar('q',e.target.value)}/>
      <select aria-label="Segmento nos resultados" value={segmento} onChange={e=>mudar('segmento',e.target.value)}>
        <option value="">Todos os segmentos</option>
        {segmentos.map(s=><option key={s}>{s}</option>)}
      </select>
      <select aria-label="Ordenar por" value={ordem} onChange={e=>mudar('ordem',e.target.value)}>
        <option value="ticker">Por código</option><option value="nome">Por nome</option><option value="segmento">Por segmento</option>
      </select>
      <button onClick={()=>set({})}>Limpar filtros</button>
    </div>
    <div className="nota" role="status">{lista ? <><b>{lista.length} de {r.data?.length} resultados</b> · Filtro e ordem aplicados aos primeiros 40 fundos da busca.</> :
      r.error ? <>Consulta indisponível. <button onClick={r.retry}>Tentar novamente</button></> : 'Buscando fundos…'}</div>
    <div className="bloco diretorio">
      <div className="colunas"><span>Fundo</span><span>Segmento</span><span>Bolsa declarada</span><span>Referência CVM</span></div>
      {lista?.map((f,i)=><Fragment key={f.cnpj}>
        {i===3 && <EspacoPublicidade posicao="fundos"/>}
        <div className="linhaFundo"><Link to={fundoUrl(f)} className="colunas">
        <span className="identidadeFundo"><Segmento nome={f.segmento}/>
          <span><b>{f.ticker || f.cnpj}</b><span>{f.nome}</span></span>
        </span>
        <RotuloSegmento nome={f.segmento}/>
        <span><span className="soMovel">Bolsa declarada · </span>{f.bolsa || 'Sem informação'}</span>
        <span>{data(f.referencia)}</span><b aria-hidden="true">›</b>
      </Link><Marcar item={f}/></div></Fragment>)}
      {lista?.length===0 && <p>Nenhum resultado. Tente outro código ou remova o filtro.</p>}
    </div>
    <p>Tickers cruzados com ISIN e CNPJ dos informes. Confirme a negociação atual na B3.</p>
  </div></div>
}
