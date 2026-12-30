import {lazy,Suspense,type ComponentProps} from 'react'
import type {Mapa as MapaCompleto} from './Mapa'
export type {Item} from './Mapa'

const Interativo=lazy(()=>import('./Mapa').then(m=>({default:m.Mapa})).catch(()=>({
  default:()=> <div className="geo" role="alert">Não foi possível carregar o mapa. <button onClick={()=>location.reload()}>Recarregar página</button></div>
})))

export function Mapa(props:ComponentProps<typeof MapaCompleto>){
  return <Suspense fallback={<div className="geo" role="status">Carregando mapa…</div>}>
    <Interativo {...props}/>
  </Suspense>
}
export function Estado({erro,retry}:{erro:boolean,retry:()=>void}){
  return <p role="status">{erro ? <>Consulta indisponível. <button onClick={retry}>Tentar novamente</button></> : 'Carregando…'}</p>
}
