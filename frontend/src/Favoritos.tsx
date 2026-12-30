import {Segmento} from './Segmento'
import {createContext, useContext, useEffect, useState, type ReactNode} from 'react'
import {Link, useSearchParams} from 'react-router-dom'
import type {Fundo} from './Catalogo'
import type {Item} from './Mapa'

const chave='mapafiis:v2:salvos'
type Salvo={tipo:'fundo'|'imovel',id:string,nome:string,legenda:string,referencia:string,segmento?:string}
const cnpjValido=(id:string)=>/^\d{2}\.\d{3}\.\d{3}\/\d{4}-\d{2}$/.test(id)
function ler(){
  try{
    const itens=JSON.parse(localStorage.getItem(chave) || '[]')
    if(Array.isArray(itens))return itens.filter((i):i is Salvo=>i && typeof i.id==='string' &&
      (i.tipo==='fundo'?cnpjValido(i.id):i.tipo==='imovel' && /^[a-f0-9]{24}$/.test(i.id)) &&
      [i.nome,i.legenda,i.referencia].every(v=>typeof v==='string'))
  }catch{ /* O navegador pode bloquear o armazenamento. */ }
  return []
}
const Contexto=createContext<{itens:Salvo[],alternar:(item:Salvo)=>void}>({itens:[],alternar:()=>{}})
export function Favoritos({children}:{children:ReactNode}){
  const [itens,definir]=useState<Salvo[]>(ler)
  const [temporario,avisar]=useState(false)
  useEffect(()=>{
    function sincronizar(e:StorageEvent){
      if(!temporario && (e.key===chave || e.key===null))definir(ler())
    }
    window.addEventListener('storage',sincronizar)
    return ()=>window.removeEventListener('storage',sincronizar)
  },[temporario])
  function alternar(item:Salvo){
    const outros=itens.filter(i=>i.id!==item.id)
    const novos=outros.length===itens.length?[item,...itens]:outros
    definir(novos)
    try{localStorage.setItem(chave,JSON.stringify(novos));avisar(false)}
    catch{avisar(true)}
  }
  return <Contexto.Provider value={{itens,alternar}}>
    {temporario && <div className="avisoLocal" role="alert">Não foi possível gravar os favoritos. Alterações válidas até recarregar a página.</div>}
    {children}
  </Contexto.Provider>
}
type Dados=Pick<Fundo,'nome'|'ticker'|'segmento'|'referencia'|'cnpj'>
export function Marcar({item}:{item:Dados|Item}){
  const salvo:Salvo='id' in item
    ? {tipo:'imovel',id:item.id,nome:item.nome || 'Sem nome informado',legenda:[item.ticker || item.cnpj,item.endereco].filter(Boolean).join(' · '),referencia:item.referencia,segmento:item.segmento}
    : {tipo:'fundo',id:item.cnpj,nome:item.ticker || item.cnpj,legenda:[item.nome,item.segmento].filter(Boolean).join(' · '),referencia:item.referencia,segmento:item.segmento}
  return <Marcador item={salvo}/>
}
function Marcador({item}:{item:Salvo}){
  const {itens,alternar}=useContext(Contexto)
  const ativo=itens.some(i=>i.id===item.id)
  const texto=(ativo?'Remover dos salvos':'Salvar')+' · '+item.nome
  return <button className="marcar" title={texto} aria-label={texto} aria-pressed={ativo} onClick={()=>alternar(item)}>
    <svg viewBox="0 0 24 24" width="21" height="21" aria-hidden="true"><path d="M5 21V4Q5 2 7 2H17Q19 2 19 4V21L12 16Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" fill={ativo?'currentColor':'none'}/></svg>
  </button>
}
export function Salvos(){
  const {itens}=useContext(Contexto)
  const [params,set]=useSearchParams()
  const filtro=params.get('tipo') || ''
  const lista=itens.filter(i=>!filtro || i.tipo===filtro)
  return <div className="pagina"><div className="conteudo">
    <small>Neste navegador</small><h1>Salvos</h1><p>Os favoritos mostram os dados do dia em que você os salvou. Abra a ficha para ver os dados atuais.</p>
    <div className="abasSalvos">
      {[['','Todos'],['imovel','Imóveis'],['fundo','Fundos']].map(([tipo,nome])=>
        <button key={tipo} aria-pressed={tipo===filtro} onClick={()=>set(tipo?{tipo}:{},{replace:true})}>{nome} ({itens.filter(i=>!tipo || i.tipo===tipo).length})</button>)}
    </div>
    <div className="favoritos">{lista.map(i=><div key={i.id} className="bloco">
      <Marcador item={i}/><small>{i.tipo==='fundo'?'Fundo':'Imóvel'} · {i.referencia.split('-').reverse().join('/')}</small>
      <Link className="resumoSalvo" to={'/'+i.tipo+'/'+encodeURIComponent(i.id)}>
        <Segmento nome={typeof i.segmento==='string'?i.segmento:''}/>
        <span><b>{i.nome}</b>{i.legenda}</span>
      </Link>
      {i.tipo==='fundo' && <Link to={'/comparar?f='+encodeURIComponent(i.id)}>Comparar →</Link>}
    </div>)}</div>
    {!lista.length && <div className="bloco">Nenhum favorito nesta seleção. Use o marcador para salvar <Link to="/">imóveis</Link> ou <Link to="/fundos">fundos</Link>.</div>}
  </div></div>
}
export function Sugestoes({ids,adicionar}:{ids:string[],adicionar:(id:string)=>void}){
  const {itens}=useContext(Contexto)
  const fundos=itens.filter(i=>i.tipo==='fundo' && !ids.includes(i.id))
  return fundos.length ? <div className="abasSalvos">Dos seus salvos
    {fundos.map(i=><button key={i.id} onClick={()=>adicionar(i.id)}>+ {i.nome}</button>)}
  </div>:null
}
