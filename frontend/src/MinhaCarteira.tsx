import {Segmento} from './Segmento'
import {useCallback,useEffect,useMemo,useRef,useState} from 'react'
import {Link} from 'react-router-dom'
import {useApi} from './api'
import {data,type Fundo} from './Catalogo'
import {Sugestoes} from './Favoritos'
import {Mapa} from './MapaSobDemanda'
import type {Perfil} from './Perfis'
import {centavos,chave,concentracao,cobertura,consolidar,dinheiro,lerPosicoes,peso,type Posicao} from './carteira'

function Consultar({id,receber}:{id:string,receber:(id:string,f:Perfil|null)=>void}){
  const r=useApi<Perfil>('/v1/fundos/'+encodeURIComponent(id)+'?incluir=carteira')
  useEffect(()=>{
    if(r.data || r.error)receber(id,r.data?.cnpj===id?r.data:null)
  },[id,r.data,r.error,receber])
  return null
}

function Editor({posicoes,atual,titulo,fechar,gravar}:{
  posicoes:Posicao[],atual?:Posicao,titulo?:string,fechar:()=>void,gravar:(lista:Posicao[])=>void
}){
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{ref.current?.showModal()},[])
  const [q,buscar]=useState('')
  const [id,escolher]=useState(atual?.cnpj || '')
  const [nome,rotular]=useState(titulo)
  const [valor,digitar]=useState(atual?(atual.centavos/100).toFixed(2).replace('.',','):'')
  const [erro,avisar]=useState('')
  const [remover,confirmar]=useState(false)
  const ids=posicoes.map(p=>p.cnpj)
  const r=useApi<Fundo[]>(q.trim() && !id?'/v1/fundos?'+new URLSearchParams({q:q.trim()}):'')
  function selecionar(cnpj:string,label?:string){
    escolher(cnpj)
    rotular(label || cnpj)
  }
  const outras=posicoes.filter(p=>p.cnpj!==id)
  return <dialog className="editor" aria-labelledby="tituloEditor" ref={ref} onClose={fechar}>
    <div className="linha"><h2 id="tituloEditor">{remover?'Remover posição?':atual?'Editar posição':'Adicionar fundo'}</h2>
      <button onClick={fechar}>Cancelar</button></div>
    {!id?<><input type="search" aria-label="Buscar fundo" placeholder="Ticker, CNPJ ou nome" value={q} maxLength={80} onChange={e=>buscar(e.target.value)}/>
      {q.trim()?<div className="sugestoes">
        {r.data?.map(f=><button key={f.cnpj} disabled={ids.includes(f.cnpj)} onClick={()=>selecionar(f.cnpj,f.ticker || f.nome)}>
          <b>{f.ticker || f.cnpj}</b>{f.nome}{ids.includes(f.cnpj) && <span>Na carteira</span>}
        </button>)}
        {r.error?<button onClick={r.retry}>Consulta indisponível. Tentar novamente</button>:!r.data?<p>Buscando…</p>:!r.data.length && <p>Nenhum fundo encontrado.</p>}
      </div>:<Sugestoes ids={ids} adicionar={selecionar}/>}
    </>:remover?<><p>{nome} · {dinheiro(atual!.centavos)}</p>
      <button className="remover" onClick={()=>gravar(outras)}>Confirmar remoção</button></>:
      <form onSubmit={e=>{
        e.preventDefault()
        const n=centavos(valor)
        if(!n || !Number.isSafeInteger(outras.reduce((s,p)=>s+p.centavos,n))){
          avisar('Informe um valor positivo válido, como 1.250,50.')
          return
        }
        const nova={cnpj:id,centavos:n}
        gravar(atual?posicoes.map(p=>p.cnpj===id?nova:p):[...posicoes,nova])
      }}>
        <div className="linha"><b>{nome}</b>{!atual && <button type="button" onClick={()=>escolher('')}>Trocar</button>}</div>
        <label>Valor da posição (R$)<input autoFocus inputMode="decimal" placeholder="1.250,50" value={valor} onChange={e=>{digitar(e.target.value);avisar('')}}/></label>
        {erro && <p role="alert">{erro}</p>}
        <div className="linha"><button className="acao">Salvar posição</button>
          {atual && <button className="remover" type="button" onClick={()=>confirmar(true)}>Remover</button>}</div>
      </form>}
  </dialog>
}

const cores=['#00765b','#3675cd','#df9513','#8559b6','#008ba1','#bc536d']
function Distribuicao({grupos,total}:{grupos:[string,number][],total:number}){
  let inicio=0
  const fatias:string[]=[]
  for(const [i,[,valor]] of grupos.entries()){
    const fim=inicio+valor/total*100
    fatias.push(cores[i%cores.length]+' '+inicio+'% '+fim+'%')
    inicio=fim
  }
  return <div className="bloco"><h2>Alocação por segmento</h2>
    <div className="rosca" aria-hidden="true" style={{background:'conic-gradient('+fatias.join(',')+')'}}><b>{grupos.length}<span>{grupos.length===1?'grupo':'grupos'}</span></b></div>
    {grupos.map(([s,v],i)=><div className="faixa" key={s}><i style={{background:cores[i%cores.length]}}/>{s}<span>{dinheiro(v)}</span><b>{peso(v,total)}</b></div>)}
  </div>
}

export default function MinhaCarteira(){
  const [posicoes,definir]=useState(lerPosicoes)
  const [editar,abrir]=useState<Posicao|'novo'>()
  const [temporaria,avisar]=useState(false)
  const [perfis,salvar]=useState<Record<string,Perfil|null>>({})
  const [busca,filtrar]=useState('')
  const [coincidentes,restringir]=useState(false)
  const [filtro,selecionar]=useState('')
  const {total,itens,pendentes,falhas,grupos}=useMemo(()=>consolidar(posicoes,perfis),[posicoes,perfis])
  const {ordem,maiores,efetivos}=useMemo(()=>concentracao(posicoes),[posicoes])
  const {localizados,locais,comuns}=useMemo(()=>cobertura(itens),[itens])
  const parcial=pendentes>0 || falhas>0
  const somenteComuns=coincidentes && comuns.size>0
  const lista=useMemo(()=>itens.filter(i=>
    (!somenteComuns || comuns.has(i.lat+','+i.lon)) && (!filtro || i.cnpj===filtro) &&
    [i.nome,i.endereco].join(' ').toLowerCase().includes(busca.trim().toLowerCase())),[itens,filtro,busca,somenteComuns,comuns])
  const pontos=useMemo(()=>lista.filter(i=>i.lat!=null && i.lon!=null),[lista])
  function gravar(novas:Posicao[]){
    try{localStorage.setItem(chave,JSON.stringify(novas));avisar(false)}
    catch{avisar(true)}
    definir(novas)
    abrir(undefined)
    restringir(false)
    selecionar('')
    filtrar('')
  }
  const receber=useCallback((id:string,f:Perfil|null)=>salvar(prev=>({...prev,[id]:f})),[])
  const atual=editar==='novo'?undefined:editar
  return <div className="pagina"><div className="conteudo pessoal">
    {posicoes.filter(p=>perfis[p.cnpj]===undefined).slice(0,3).map(p=><Consultar key={p.cnpj} id={p.cnpj} receber={receber}/>)}
    <small>Neste navegador</small>
    <div className="linha"><h1>Minha carteira</h1><button className="acao" onClick={()=>abrir('novo')}>+ Adicionar fundo</button></div>
    <p>Valores informados por você, sem atualização de cotações. A carteira fica salva apenas neste navegador.</p>
    {temporaria && <p role="alert">O navegador não permitiu salvar. As alterações serão perdidas ao sair da tela.</p>}
    {editar && <Editor posicoes={posicoes} atual={atual} titulo={atual && (perfis[atual.cnpj]?.ticker || atual.cnpj)} fechar={()=>abrir(undefined)} gravar={gravar}/>}
    {!posicoes.length?<div className="bloco inicioCarteira"><h2>Adicione seu primeiro fundo</h2>
      <p>Informe o valor total da posição para visualizar a distribuição por segmento e os imóveis declarados à CVM.</p>
      <Link to="/fundos">Explorar fundos →</Link></div>:<>
      {pendentes>0 && <p role="status">Consultando informes de {pendentes} {pendentes===1?'fundo':'fundos'}…</p>}
      {falhas>0 && <p role="alert">Há informes indisponíveis. Os valores foram mantidos, mas a lista e o mapa estão incompletos. <button onClick={()=>salvar(Object.fromEntries(Object.entries(perfis).filter(([,f])=>f)))}>Tentar novamente</button></p>}
      <dl className="numeros">
        <div><dt>Total informado</dt><dd>{dinheiro(total)}</dd></div>
        <div><dt>Fundos</dt><dd>{posicoes.length}</dd></div>
        <div><dt>Maior posição</dt><dd>{peso(ordem[0].centavos,total)}</dd></div>
        <div><dt>Fundos efetivos</dt><dd>{efetivos.toLocaleString('pt-BR',{maximumFractionDigits:2})}</dd></div>
      </dl>
      <details className="metodo"><summary>Como interpretar a concentração?</summary>
        <p>A maior posição é o percentual do valor total aplicado no fundo de maior peso. O número de fundos efetivos mostra quantos fundos com pesos iguais teriam a mesma concentração. Ele equivale a 1 dividido pela soma dos quadrados dos pesos de cada fundo.</p>
        <p>Por exemplo, dois fundos com 50% cada equivalem a 2 fundos efetivos. Com 90% e 10%, o resultado cai para 1,22. O cálculo considera todos os valores informados, mesmo sem dados da CVM.</p>
      </details>
      <div className="paineis">
        <Distribuicao grupos={grupos} total={total}/>
        <div className="bloco mapaPessoal"><h2>Mapa da carteira</h2>
          <p className="cobertura">{parcial?'Cobertura parcial':'Cobertura da carteira'} · {itens.length
            ? <><b>{peso(localizados,itens.length)}</b> ({localizados} de {itens.length} registros) · {locais} {locais===1?'ponto':'pontos'}</>
            : 'Sem registros disponíveis'}</p>
          <select aria-label="Filtrar imóveis por fundo" value={filtro} onChange={e=>selecionar(e.target.value)}>
            <option value="">Todos os fundos</option>
            {posicoes.map(({cnpj})=><option key={cnpj} value={cnpj}>{perfis[cnpj]?.ticker || cnpj}</option>)}
          </select>
          {comuns.size>0 && <label className="coincidentes"><input type="checkbox" checked={somenteComuns} onChange={e=>restringir(e.target.checked)}/> Só pontos com vários fundos ({comuns.size})</label>}
          {pontos.length?<Mapa itens={pontos}/>:<p>{pendentes?'Consultando localizações…':'Nenhum registro com coordenadas nesta seleção.'}</p>}
          <p>O mapa mostra registros com coordenadas. Fundos no mesmo ponto podem declarar imóveis diferentes.</p>
        </div>
      </div>
      <div className="bloco serie"><h2>Meus fundos</h2>
        {ordem.length>3 && <p className="tresMaiores">Os três maiores fundos representam <b>{peso(maiores,total)}</b> do total informado.</p>}
        {ordem.map(p=>{
          const f=perfis[p.cnpj]
          return <div className="posicao" key={p.cnpj}>
            <Link to={'/fundo/'+encodeURIComponent(p.cnpj)}><Segmento nome={f?.segmento || ''}/>{f?.ticker || p.cnpj}</Link>
            <span>{f?(f.segmento || 'Sem segmento')+' · '+data(f.referencia):f===null?'Informe indisponível':'Carregando…'}</span>
            <b>{dinheiro(p.centavos)}</b><span className="pesoPosicao">{peso(p.centavos,total)}<i aria-hidden="true" style={{width:(100*p.centavos/total)+'%'}}/></span>
            <button aria-label={'Editar '+(f?.ticker || p.cnpj)} onClick={()=>abrir(p)}>Editar</button>
          </div>
        })}
      </div>
      <div className="bloco serie"><h2>Imóveis declarados</h2>
        <input type="search" aria-label="Buscar imóveis" placeholder="Buscar na lista e no mapa" value={busca} onChange={e=>filtrar(e.target.value)}/>
        {(filtro || busca || somenteComuns) && <button className="limpar" onClick={()=>{selecionar('');filtrar('');restringir(false)}}>Limpar filtros da carteira</button>}
        <p>{lista.length} registros · {pontos.length} com localização. Um mesmo endereço pode aparecer em mais de um informe.</p>
        <div className="ativos">{lista.map(i=><Link key={i.cnpj+i.id} to={'/imovel/'+i.id}><b>{i.ticker || i.cnpj} · {i.nome || 'Sem nome informado'} →</b>
          <span>{i.endereco || 'Endereço ausente'}{i.lat==null?' · Sem localização':''}</span></Link>)}</div>
      </div>
    </>}
  </div></div>
}
