import {Segmento, RotuloSegmento} from './Segmento'
import {useState} from 'react'
import {Link,useSearchParams} from 'react-router-dom'
import {data,fundoUrl,type Fundo} from './Catalogo'
import {Marcar,Sugestoes} from './Favoritos'
import type {Perfil} from './Perfis'
import {useApi} from './api'

import {composicao} from './composicao'
import {peso} from './carteira'

function usePerfil(id?:string){
  return useApi<Perfil>(id?'/v1/fundos/'+encodeURIComponent(id)+'?incluir=carteira':'')
}

function Composicao({fundos}:{fundos:Perfil[]}){
  const {tipos,colunas,datasDistintas}=composicao(fundos)
  return <>
    {datasDistintas && <p className="datasComparar" role="status">Os informes têm datas diferentes. Confira a referência de cada fundo antes de comparar.</p>}
    <section className="bloco composicao">
      <h2>Composição por tipo de imóvel</h2>
      <p>Cada percentual usa o total de registros do próprio fundo. Um imóvel pode aparecer mais de uma vez. O traço indica uma carteira sem registros.</p>
      {tipos.length ? <div role="region" aria-label="Composição das carteiras" tabIndex={0}>
        <table aria-label="Registros por tipo de imóvel">
          <thead><tr><th scope="col">Tipo de imóvel</th>{fundos.map(f=><th key={f.cnpj} scope="col">{f.ticker || f.cnpj}</th>)}</tr></thead>
          <tbody>{tipos.map(tipo=><tr key={tipo}>
            <th scope="row">{tipo}</th>
            {colunas.map(({contagem,total},i)=>{
              const n=contagem.get(tipo) ?? 0
              return <td key={fundos[i].cnpj}>{total ? <>
                <b>{peso(n,total)}</b> · {n} {n===1?'registro':'registros'}
                <span aria-hidden="true"><i style={{width:(100*n/total)+'%'}}/></span>
              </>:'—'}</td>
            })}
          </tr>)}</tbody>
        </table>
      </div>:<p>Nenhum registro nos informes selecionados.</p>}
    </section>
  </>
}

function Coluna({id,remover,r}:{id:string,remover:()=>void,r:ReturnType<typeof usePerfil>}){
  const f=r.data
  const localizados=f?.carteira.filter(i=>i.lat!=null && i.lon!=null).length ?? 0
  const titulo=f?.ticker || id
  return <div className="colunaFundo">
    <div>
      <button className="excluir" aria-label={'Retirar '+titulo} onClick={remover}>×</button>
      {f ? <><Link to={fundoUrl(f)}><Segmento nome={f.segmento}/><b>{titulo}</b>{f.nome}</Link><Marcar item={f}/></> :
        <span role="status">{id} {r.error?<><p>Dados indisponíveis.</p><button onClick={r.retry}>Tentar novamente</button></>:'Carregando…'}</span>}
    </div>
    {f && <>
      <div>{data(f.referencia)}</div>
      <div><RotuloSegmento nome={f.segmento}/></div>
      <div><strong>{f.total_imoveis}</strong></div>
      <div>{f.area_total==null?'—':f.area_total.toLocaleString('pt-BR')}</div>
      <div>{f.total_tipos}</div>
      <div>{localizados} de {f.total_imoveis}
        {f.total_imoveis>0 && <progress aria-label={'Cobertura de '+titulo} max={f.total_imoveis} value={localizados}/>}
      </div>
      <div>{f.administrador || '—'}</div>
    </>}
  </div>
}
export default function Comparar(){
  const [params,set]=useSearchParams()
  const ids=[...new Set(params.getAll('f').filter(id=>/^\d{2}\.\d{3}\.\d{3}\/\d{4}-\d{2}$/.test(id)))].slice(0,3)
  const consultas=[usePerfil(ids[0]),usePerfil(ids[1]),usePerfil(ids[2])]
  const fundos=consultas.flatMap(r=>r.data?[r.data]:[])
  const [q,buscar]=useState('')
  const r=useApi<Fundo[]>(q.trim() && ids.length<3?'/v1/fundos?'+new URLSearchParams({q:q.trim()}):'')
  function adicionar(id:string){
    if(ids.length>=3 || ids.includes(id))return
    set({f:[...ids,id]})
    buscar('')
  }
  return <div className="pagina"><div className="conteudo comparar">
    <small>Carteiras imobiliárias · CVM</small>
    <h1>Comparar fundos</h1>
    <p>Escolha até três fundos. Para compartilhar a comparação, copie o endereço desta página.</p>
    {ids.length<3 ? <div className="bloco incluir">
      <input type="search" aria-label="Adicionar fundo" maxLength={80} placeholder="Adicionar por ticker, nome ou CNPJ" value={q} onChange={e=>buscar(e.target.value)}/>
      {q.trim() ? <div className="sugestoes">
        {r.data?.map(f=><button key={f.cnpj} disabled={ids.includes(f.cnpj)} onClick={()=>adicionar(f.cnpj)}>
          <b>{f.ticker || f.cnpj}</b> {f.nome}<span>{ids.includes(f.cnpj)?'Selecionado':'Adicionar +'}</span>
        </button>)}
        {r.error?<button onClick={r.retry}>Consulta indisponível. Tentar novamente</button>:
          !r.data?<p role="status">Buscando…</p>:!r.data.length && <p role="status">Nenhum fundo encontrado.</p>}
      </div>:<Sugestoes ids={ids} adicionar={adicionar}/>}
    </div>:<p>Para trocar um fundo, retire um dos três selecionados.</p>}
    {ids.length>0 && <>
      <span className="soMovel">Deslize para ver as outras colunas.</span>
      <div className="gradeComparar" tabIndex={0} role="region" aria-label="Comparação de fundos" style={{gridTemplateColumns:'minmax(115px, .7fr) repeat('+ids.length+',minmax(155px,1fr))'}}>
        <div className="colunaFundo rotulos">
          {['Fundo','Referência','Segmento','Registros','Área declarada (m²)','Tipos de imóvel','Com localização','Administrador'].map(v=><div key={v}>{v}</div>)}
        </div>
        {ids.map((id,i)=><Coluna r={consultas[i]} key={id} id={id} remover={()=>set({f:ids.filter(v=>v!==id)})}/>)}
      </div>
      <p>A área é a soma declarada, sem ponderação por participação. O traço indica dado indisponível.</p>
      {fundos.length===ids.length && <Composicao fundos={fundos}/>}
    </>}
    {!ids.length && <div className="bloco vazio"><h2>Quais carteiras você quer comparar?</h2>
      <p>Compare o segmento, a área declarada e a quantidade de registros com localização.</p>
      <Link to="/fundos">Explorar o catálogo →</Link></div>}
  </div></div>
}
