import {agrupar} from './agrupar'
import {memo,useEffect, useEffectEvent, useMemo, useRef, useState} from 'react'
import {Link} from 'react-router-dom'
import {type Fundo, fundoUrl, data} from './Catalogo'
import { divIcon, type TileEvent, type TileErrorEvent, type TileLayer as Camada } from 'leaflet'
import { Popup, Marker, MapContainer, TileLayer, ZoomControl, useMap } from 'react-leaflet'
import { type Ponto, useLocalizados } from './api'
import 'leaflet/dist/leaflet.css'
export type Item = Fundo & {id:string, endereco:string, fundo:string, qualidade:string, area:number|null, tipo:string, lat:number|null, lon:number|null, precisao:string}
type Local = Item|Ponto
const contar=(locais:Local[])=>locais.reduce((n,i)=>n+('registros' in i?i.registros:1),0)
type Navegacao = {filtro:string,carga?:string,todas:boolean,alternar:()=>void,lidos:number,falha?:string,repetir:()=>void,pagina:number,mais:boolean,ir:(pagina:number)=>void,bbox:string|null, mudar:(valor:string)=>void, carregando:boolean, erro:boolean}
function Enquadrar({pontos,nav,foco}:{pontos:Local[],nav?:Navegacao,foco?:Item}) {
  const map=useMap()
  const mudar=useEffectEvent((valor:string)=>nav?.mudar(valor))
  const interativo=!!nav
  const caixa=nav?.bbox ?? null
  const carregando=nav?.carregando
  const anterior=useRef<string|null|undefined>(undefined)
  useEffect(()=>{
    // O enquadramento automático pode emitir moveend após o ResizeObserver.
    // Só transformar em filtro movimentos iniciados fora desse ajuste.
    let iniciado=false
    function iniciar(){iniciado=true}
    function ajustar(){
      const tamanho=map.getContainer()
      if(!tamanho.clientWidth || !tamanho.clientHeight) return
      map.off('movestart',iniciar).off('moveend',mover)
      iniciado=false
      map.invalidateSize({pan:false})
      if(foco && foco.lat!=null && foco.lon!=null){
        map.setView([foco.lat,foco.lon],Math.max(15,map.getZoom()),{animate:false})
        anterior.current=undefined
      } else if(caixa && anterior.current!==caixa){
        const [o,s,l,n]=caixa.split(',').map(Number)
        if(o>=-180 && l<=180 && s>=-90 && n<=90 && o<l && s<n)
          map.fitBounds([[s,o],[n,l]],{animate:false})
      } else if(!caixa && !carregando){
        if(pontos.length) map.fitBounds(pontos.map(i=>[i.lat!,i.lon!]),{padding:[50,50],maxZoom:16,animate:false})
        else map.setView([-15,-51],4,{animate:false})
      }
      if(!foco) anterior.current=caixa
      if(interativo) map.on('movestart',iniciar).on('moveend',mover)
    }
    function mover(){
      if(!iniciado)return
      iniciado=false
      const b=map.getBounds()
      const valor=[Math.max(-180,b.getWest()),b.getSouth(),Math.min(180,b.getEast()),b.getNorth()]
        .map(v=>v.toFixed(6)).join(',')
      if(valor===anterior.current) return
      anterior.current=valor
      mudar(valor)
    }
    ajustar()
    const observer=new ResizeObserver(ajustar)
    observer.observe(map.getContainer())
    return ()=>{observer.disconnect();map.off('movestart',iniciar).off('moveend',mover)}
  },[map,pontos,caixa,carregando,interativo,foco])
  return null
}
function RegistrosPonto({locais,fechar,nav}:{locais:Local[],nav?:Navegacao,fechar:()=>void}) {
  const params=new URLSearchParams(nav?.filtro)
  const lat=locais.map(i=>i.lat!),lon=locais.map(i=>i.lon!)
  const margem=0.0000001
  params.set('bbox',[Math.min(...lon)-margem,Math.min(...lat)-margem,
    Math.max(...lon)+margem,Math.max(...lat)+margem].map(n=>n.toFixed(9)).join(','))
  if(nav?.carga) params.set('carga',nav.carga)
  const detalhes=useLocalizados<Item>(nav?.carga?params.toString():'')
  const esperados=new Map(locais.map(i=>[i.lat+','+i.lon,'registros' in i?i.registros:1]))
  const grupo=nav?.carga?(detalhes.itens??[]).filter(i=>esperados.has(i.lat+','+i.lon)):
    locais.filter((i):i is Item=>'id' in i)
  for(const i of grupo){
    const chave=i.lat+','+i.lon
    esperados.set(chave,esperados.get(chave)!-1)
  }
  const divergente=nav?.carga && detalhes.itens && [...esperados.values()].some(n=>n!==0)
  const falha=divergente?'Os pontos mudaram. Atualize o mapa.':detalhes.erro
  const dialogo=useRef<HTMLDialogElement>(null)
  const fundos=new Set(grupo.map(i=>i.cnpj)).size
  useEffect(()=>{dialogo.current?.showModal()},[])
  return <dialog ref={dialogo} className="registrosPonto" aria-labelledby="tituloPonto"
    onClose={fechar} onClick={e=>{if(e.target===e.currentTarget)e.currentTarget.close()}}>
    <div>
      <div className="linha">
        <small>{nav?.todas?'Todas as páginas':'Nesta página'}</small>
        <button onClick={()=>dialogo.current?.close()}>Fechar</button>
      </div>
      {nav?.carga && (falha || !detalhes.itens) ? <>
        <h2 id="tituloPonto">Registros do mapa</h2>
        {falha ? <div role="alert">{falha}
          <button onClick={()=>{fechar();nav.repetir()}}>Atualizar mapa</button>
        </div> : <p role="status">Carregando registros… {detalhes.lidos}</p>}
      </> : <>
      <h2 id="tituloPonto">{grupo.length} {grupo.length===1?'registro':'registros'} · {fundos} {fundos===1?'fundo':'fundos'}</h2>
      <p>{grupo.some(i=>i.lat!==grupo[0].lat || i.lon!==grupo[0].lon)
        ? 'Estes registros estão em coordenadas próximas e distintas.'
        : 'Uma mesma coordenada pode representar imóveis diferentes.'}</p>
      <ul>{grupo.map(i=><li key={i.id}>
        <Link to={fundoUrl(i)}>{i.ticker || i.cnpj} · {i.fundo}</Link>
        <Link className="imovelPonto" to={'/imovel/'+i.id}>{i.nome || 'Ver registro do imóvel'}</Link>
        <div>{i.endereco}</div>
        <div className="fontePonto">CVM · {data(i.referencia)} · {i.precisao || 'Precisão não informada'}</div>
      </li>)}</ul></>}
    </div>
  </dialog>
}
const Marcadores=memo(function Marcadores({locais,abrir}:{locais:Map<string,Local[]>,abrir:(itens:Local[])=>void}){
  const map=useMap()
  const [zoom,definirZoom]=useState(map.getZoom())
  useEffect(()=>{
    const atualizar=()=>definirZoom(map.getZoom())
    atualizar()
    map.on('zoomend',atualizar)
    return ()=>{map.off('zoomend',atualizar)}
  },[map])

  const grupos=agrupar(locais,p=>map.project(p,zoom))
  return grupos.map(({chave,posicao,itens,quantidade})=>{
    const n=contar(itens)
    const conjunto=quantidade>1
    const ampliar=conjunto && zoom<map.getMaxZoom()
    const titulo=conjunto
      ? (ampliar?'Ampliar':'Ver')+' '+quantidade+' locais com '+n+' registros'
      : n===1?'Ver registro neste ponto':'Ver '+n+' registros neste ponto'
    function acionar(){
      if(!ampliar) return abrir(itens)
      map.fitBounds(itens.map(i=>[i.lat!,i.lon!] as [number,number]),{padding:[48,48],animate:false})
    }
    const lado=conjunto?40:32
    return <Marker key={chave} position={posicao}
      icon={divIcon({className:conjunto?'pontoCvm conjunto':'pontoCvm',
        html:`<span aria-hidden="true">${n}</span><span class="rotuloPonto">${titulo}</span>`,iconSize:[lado,lado]})}
      title={titulo} autoPanOnFocus={false} zIndexOffset={n}
      eventHandlers={{click:acionar,keydown:({originalEvent:e})=>{
        if(e.key==='Enter' || e.key===' '){
          e.preventDefault()
          acionar()
        }
      }}}/>
  })
})

function Ficha({item,teclado,fechar}:{item:Item,teclado:boolean,fechar:()=>void}){
  const link=useRef<HTMLAnchorElement>(null)
  useEffect(()=>{
    if(!teclado)return
    const frame=requestAnimationFrame(()=>link.current?.focus({preventScroll:true}))
    return ()=>cancelAnimationFrame(frame)
  },[teclado])
  return <div className="ficha" onKeyDown={e=>{
    if(e.key==='Escape'){
      e.preventDefault()
      e.stopPropagation()
      fechar()
    }
  }}>
    <b>{item.nome || 'Sem nome informado'}</b>
    <span>{item.ticker || item.cnpj} · {item.precisao}</span>
    <Link ref={link} to={'/imovel/'+item.id} aria-label={'Ver imóvel · '+(item.nome || item.ticker || item.cnpj)}>Ver imóvel →</Link>
    <button className="fecharFicha" aria-label="Fechar ficha do imóvel" onClick={fechar}>×</button>
  </div>
}

export function Mapa({itens,nav,foco,teclado=false,limpar}:{itens:Local[],nav?:Navegacao,foco?:Item,teclado?:boolean,limpar?:(retornar?:boolean)=>void}) {
  const [semBase,avisar]=useState(false)
  const base=useRef<Camada>(null)
  const falhas=useRef(new Set<HTMLElement>())
  const [lento,mostrarDemora]=useState(false)
  const pendentes=useRef(new Map<HTMLElement,number>())
  const atrasados=useRef(new Set<HTMLElement>())
  useEffect(()=>{
    const timers=pendentes.current
    return ()=>{ timers.forEach(id=>clearTimeout(id)); timers.clear() }
  },[])
  const eventos=useMemo(()=>{
    function concluir(tile:HTMLElement){
      clearTimeout(pendentes.current.get(tile))
      pendentes.current.delete(tile)
      if(atrasados.current.delete(tile) && !atrasados.current.size) mostrarDemora(false)
    }
    function liberar({tile}:TileEvent){
      concluir(tile)
      if(falhas.current.delete(tile) && !falhas.current.size) avisar(false)
    }
    return {
      tileloadstart:({tile}:TileEvent)=>{
        pendentes.current.set(tile,window.setTimeout(()=>{
          atrasados.current.add(tile)
          mostrarDemora(true)
        },8000))
      },
      tileerror:({tile}:TileErrorEvent)=>{
        concluir(tile)
        falhas.current.add(tile)
        avisar(true)
      },
      tileload:liberar,
      tileunload:liberar,
      tileabort:liberar,
    }
  },[])
  function recarregar(){
    pendentes.current.forEach(id=>clearTimeout(id))
    pendentes.current.clear()
    atrasados.current.clear()
    mostrarDemora(false)
    falhas.current.clear()
    avisar(false)
    base.current?.redraw()
  }
  // Uma nova referência faz o Leaflet remontar o balão e perder o foco
  // quando um mosaico termina de carregar ou falha.
  const posicaoFicha=useMemo<[number,number]|undefined>(()=>
    foco?.lat!=null && foco.lon!=null ? [foco.lat,foco.lon] : undefined,[foco])
  const [ativo,selecionar]=useState<Local[]>()
  const pontos=useMemo(()=>itens.filter(i=>i.lat!=null && i.lon!=null),[itens])
  const total=contar(pontos)
  const locais=useMemo(()=>{
    const locais=new Map<string,Local[]>()
    for(const i of pontos){
      const k=i.lat+','+i.lon
      const grupo=locais.get(k)
      if(grupo) grupo.push(i)
      else locais.set(k,[i])
    }
    return locais
  },[pontos])
  return <div className="geo" role="region" aria-label="Mapa interativo de imóveis">
    <MapContainer zoomControl={false} center={[-15,-51]} zoom={4} minZoom={3} maxBounds={[[-60,-110],[35,5]]} style={{height:'100%'}}>
      <ZoomControl zoomInTitle="Aproximar mapa" zoomOutTitle="Afastar mapa"/>
      <TileLayer ref={base} eventHandlers={eventos} url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution='© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · Powered by <a href="https://www.geoapify.com/">Geoapify</a>'/>
      <Enquadrar pontos={pontos} nav={nav} foco={foco}/>
      {foco && posicaoFicha && <Popup key={foco.id} position={posicaoFicha}
        closeButton={false} autoPan={false} offset={[0,-15]} eventHandlers={{remove:()=>limpar?.()}}>
        <Ficha item={foco} teclado={teclado} fechar={()=>limpar?.(true)}/>
      </Popup>}
      <Marcadores locais={locais} abrir={selecionar}/>
    </MapContainer>
    {(semBase || lento) && <div className="avisoBase">
      <span role="status">{semBase?'Mapa de fundo indisponível':'Mapa de fundo demorando'}</span>
      <button type="button" onClick={recarregar} aria-label="Recarregar fundo do mapa">Recarregar</button>
    </div>}
    {ativo && <RegistrosPonto nav={nav} locais={ativo} fechar={()=>selecionar(undefined)}/>}
    {nav && <div className="opcoesMapa">
      <button aria-pressed={nav.todas} onClick={nav.alternar}>Todas as páginas</button>
      {nav.bbox && <button onClick={()=>nav.mudar('')}>Remover recorte</button>}
    </div>}
    {nav?.falha ? <div className="semMapa falhaMapa" role="alert">{nav.falha}
      <button onClick={nav.repetir}>Tentar novamente</button></div> :
      nav?.carregando ? <div className="semMapa" role="status">{nav.todas?'Carregando localizados… '+nav.lidos:'Buscando imóveis…'}</div> : nav?.erro ?
      <div className="semMapa">Consulta indisponível. Tente novamente na lista.</div> :
      !pontos.length && <div className="semMapa">{nav?.todas && !nav.bbox?'Nenhum registro localizado para esta busca.':nav?.bbox ? 'Nenhum imóvel nesta área. Afaste o zoom ou remova o recorte.' : ' Nenhum ponto confirmado nesta página. Consulte os endereços na lista.'}</div>}
    {nav?.todas ? <div className="legenda totalMapa" role="status">
      <b>Todas as páginas</b>
      <span>{nav.carregando?'Carregando…':nav.erro?'Sem dados':
        `${total} ${total===1?'registro':'registros'} · ${locais.size} ${locais.size===1?'local':'locais'}`}</span>
    </div> : nav ? <nav className="legenda paginasMapa" aria-label="Páginas do mapa">
      <button aria-label="Página anterior do mapa" disabled={nav.carregando || nav.pagina<=1}
        onClick={()=>nav.ir(nav.pagina-1)}>‹</button>
      <div aria-live="polite" aria-atomic="true">
        <b>Página {nav.pagina}</b>
        <span>{nav.carregando?'Carregando…':nav.erro?'Sem dados':
          `${pontos.length} de ${itens.length} no mapa · ${locais.size} ${locais.size===1?'local':'locais'}`}</span>
      </div>
      <button aria-label="Próxima página do mapa" disabled={nav.carregando || !nav.mais}
        onClick={()=>nav.ir(nav.pagina+1)}>›</button>
    </nav> : <div className="legenda">{pontos.length ? `${total} ${total===1?'registro':'registros'} no mapa` : 'Sem localização'}</div>}
  </div>
}
