import {useEffect, useRef, useState} from 'react'
import {Link} from 'react-router-dom'
import './publicidade.css'

type Posicao = 'explorar' | 'fundos' | 'fundo'
type Escolha = 'aceito' | 'recuso'
const chave = 'mapafiis:publicidade:v1'
const env = import.meta.env
const slots = {explorar:env.VITE_AD_EXPLORAR, fundos:env.VITE_AD_FUNDOS, fundo:env.VITE_AD_FUNDO}
const layout = env.VITE_AD_LAYOUT
const ativo = env.MODE === 'staging' && env.VITE_ADSENSE_ATIVO === '1'
  && Object.values(slots).every(id => /^\d{10}$/.test(id ?? '')) && !!layout?.trim()
const cliente = 'ca-pub-5841701274777050'

function ler(): Escolha | null {
  try {
    const valor = localStorage.getItem(chave)
    if (valor === 'aceito' || valor === 'recuso') return valor
  } catch { /* Sem armazenamento, bloquear publicidade. */ }
  return null
}

let carregador: Promise<void> | undefined
function carregar() {
  return carregador ??= new Promise<void>((resolve,reject)=>{
    const script = document.createElement('script')
    script.async = true
    script.crossOrigin = 'anonymous'
    script.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + cliente
    script.onload = () => resolve()
    script.onerror = reject
    document.head.append(script)
  })
}

function usePreferencia(){
  const [valor, definir] = useState(ler)
  useEffect(()=>{
    function atualizar(){
      const novo = ler()
      if (novo !== 'aceito' && carregador) location.reload()
      definir(novo)
    }
    window.addEventListener('storage', atualizar)
    window.addEventListener(chave, atualizar)
    window.addEventListener('pageshow', atualizar)
    return ()=>{
      window.removeEventListener('storage', atualizar)
      window.removeEventListener(chave, atualizar)
      window.removeEventListener('pageshow', atualizar)
    }
  },[])
  return {valor, definir}
}

export function Preferencias({painel=false}:{painel?:boolean}){
  const {valor, definir} = usePreferencia()
  const [erro, falhou] = useState(false)
  function escolher(novo:Escolha){
    try {
      localStorage.setItem(chave,novo)
      definir(novo)
      falhou(false)
      window.dispatchEvent(new Event(chave))
    } catch {
      falhou(true)
      if (novo === 'recuso') {
        try { localStorage.removeItem(chave) } catch { /* orientar limpeza manual */ }
        definir('recuso')
        window.dispatchEvent(new Event(chave))
      }
    }
  }
  if (!ativo) return painel ? <p>A publicidade está desativada. Nenhum cookie de anúncio é necessário para usar o mapa.</p> : null
  if (!painel && valor && !erro) return null
  return <div role="region" className={'preferenciaAds'+(painel?'':' avisoAds')} aria-label="Cookies de publicidade">
    <strong>Cookies de publicidade</strong>
    <p>Podemos usar cookies do Google para exibir, personalizar e medir anúncios? Você pode recusar e continuar usando o site. Altere sua escolha em <Link to="/privacidade">Privacidade</Link>.</p>
    {painel && <p role="status">Escolha atual — {valor ?? 'pendente'}</p>}
    <div>
      <button type="button" onClick={()=>escolher('recuso')}>Recusar</button>
      <button type="button" onClick={()=>escolher('aceito')}>Aceitar</button>
    </div>
    {erro && <p role="alert">Não foi possível salvar. Confira as permissões de armazenamento do navegador.</p>}
  </div>
}

function Bloco({posicao}:{posicao:Posicao}){
  const ref = useRef<HTMLModElement>(null)
  const [vazio, ocultar] = useState(false)
  useEffect(()=>{
    const el = ref.current
    if (!el || !window.IntersectionObserver) { ocultar(true); return }
    let cancelado = false
    const estado = new MutationObserver(()=>{
      if (['unfilled','unfill-optimized'].includes(el.dataset.adStatus ?? '')) ocultar(true)
    })
    estado.observe(el,{attributes:true,attributeFilter:['data-ad-status']})
    const vista = new IntersectionObserver(([item])=>{
      if (cancelado || !item.isIntersecting || !el.offsetWidth || ler() !== 'aceito') return
      vista.disconnect()
      carregar().then(()=>{
        if (cancelado || !el.isConnected || ler() !== 'aceito') return
        const w = window as Window & {adsbygoogle?:object[]}
        ;(w.adsbygoogle ??= []).push({})
      }).catch(()=>ocultar(true))
    },{rootMargin:'200px'})
    vista.observe(el)
    return ()=>{cancelado=true; vista.disconnect(); estado.disconnect()}
  },[posicao,vazio])
  if (vazio) return null
  const feed = posicao === 'fundos'
  return <aside className="espacoPublicidade" data-posicao={posicao} aria-label="Publicidade">
    Publicidade
    <ins ref={ref} className="adsbygoogle" data-ad-client={cliente} data-ad-slot={slots[posicao]}
      data-ad-format={feed?'fluid':'horizontal'} data-ad-layout-key={feed?layout:undefined}
      data-full-width-responsive={feed?undefined:'true'} style={{display:'block'}}/>
  </aside>
}

function Opcional({posicao}:{posicao:Posicao}){
  const {valor} = usePreferencia()
  return valor === 'aceito' ? <Bloco posicao={posicao}/> : <Preferencias/>
}

export function EspacoPublicidade({posicao}: {posicao: Posicao}) {
  if (ativo) return <Opcional posicao={posicao}/>
  if (!env.DEV || env.VITE_PREVIA_ADSENSE !== '1') return null
  return <aside className="espacoPublicidade" data-posicao={posicao} aria-label="Publicidade">
    Publicidade
    <div>{posicao === 'fundos' ? 'In-feed' : 'Display'} · Prévia local</div>
  </aside>
}
