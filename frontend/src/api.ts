import {consultar} from './sessao'
import { useEffect, useState } from 'react'

const API = '/api'
const requisitar = consultar

export function useApi<T>(path: string) {
  const [attempt, retry] = useState(0)
  const key = path + '#' + attempt
  const [result, setResult] = useState<{ key: string, data?: T }>()
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      requisitar(API + path,controller.signal)
        .then(response => {
          if (!response.ok) throw Error(String(response.status))
          return response.json()
        })
        .then(data => { if (!controller.signal.aborted) setResult({ key, data }) })
        .catch(() => { if (!controller.signal.aborted) setResult({ key }) })
    }, path.includes('imoveis?') || path.includes('fundos?') ? 180 : 0)
    return () => { clearTimeout(timer); controller.abort() }
  }, [path, key])
  return {
    data: result?.key === key ? result.data : undefined,
    loading: !!path && result?.key !== key,
    error: result?.key === key && !result.data,
    retry: () => retry(n => n + 1),
  }
}

export type Ponto = {lat:number,lon:number,registros:number}
type Resumo = {carga:string,pontos:Ponto[],total:number}

function validarResumo(d:Resumo){
  if(!d || !/^[a-f0-9]{64}$/.test(d.carga) || !Array.isArray(d.pontos) || d.pontos.length>900) throw Error()
  const vistos=new Set<string>()
  let total=0
  for(const {lat,lon,registros} of d.pontos){
    const chave=lat+','+lon
    if(!Number.isFinite(lat)||Math.abs(lat)>90||!Number.isFinite(lon)||Math.abs(lon)>180||
       !Number.isSafeInteger(registros)||registros<1||vistos.has(chave)) throw Error()
    vistos.add(chave)
    total+=registros
  }
  if(!Number.isSafeInteger(total)||total!==d.total) throw Error()
  return d
}

// Uma consulta por vez. Nunca apresentar uma coleção parcial como completa.
export function useLocalizados<T extends {id:string,lat:number|null,lon:number|null}>(filtro:string,compacto=false){
  const [tentativa,repetir]=useState(0)
  const chave=filtro+'#'+tentativa+compacto
  const [estado,salvar]=useState<{chave:string,itens?:T[],resumo?:Resumo,erro?:string,lidos:number}>()
  useEffect(()=>{
    salvar(undefined)
    if(!filtro) return
    const controle=new AbortController()
    const itens:T[]=[]
    const ids=new Set<string>()
    async function carregar(){
      const signal=AbortSignal.any([controle.signal,AbortSignal.timeout(165000)])
      if(compacto){
        const params=new URLSearchParams(filtro)
        params.delete('localizados')
        const resposta=await requisitar(API+'/v1/pontos?'+params,signal)
        if(resposta.ok){
          const resumo=validarResumo(await resposta.json())
          signal.throwIfAborted()
          salvar({chave,resumo,lidos:resumo.total})
          return
        }
        if(resposta.status===422){
          salvar({chave,lidos:0,erro:'Mais de 900 locais. Refine a busca ou selecione um tipo.'})
          return
        }
        // Compatibilidade com uma versão anterior da API durante a transição.
        if(resposta.status!==404) throw Error()
      }
      for(let pagina=1;pagina<=30;pagina++){
        const resposta=await requisitar(API+'/v1/imoveis?'+filtro+'&pagina='+pagina,signal)
        if(resposta.status===409){
          salvar({chave,lidos:0,erro:'A carga mudou. Feche e atualize o mapa.'})
          return
        }
        if(!resposta.ok) throw Error()
        const dados=await resposta.json()
        signal.throwIfAborted()
        if(!Array.isArray(dados.itens) || dados.itens.length>30 || (pagina>1 && !dados.itens.length) || typeof dados.mais!=='boolean' ||
           (dados.mais && dados.itens.length!==30)) throw Error()
        for(const i of dados.itens){
          if(typeof i.id!=='string' || !i.id.trim() || ids.has(i.id) ||
             !Number.isFinite(i.lat) || Math.abs(i.lat)>90 ||
             !Number.isFinite(i.lon) || Math.abs(i.lon)>180) throw Error()
          ids.add(i.id)
          itens.push(i)
        }
        if(!dados.mais){
          salvar({chave,itens,lidos:itens.length})
          return
        }
        salvar({chave,lidos:itens.length})
      }
      salvar({chave,lidos:itens.length,erro:'Mais de 900 registros. Refine a busca ou selecione um tipo.'})
    }
    const timer=setTimeout(()=>carregar().catch(()=>{
      if(!controle.signal.aborted) salvar({chave,lidos:0,erro:'Não foi possível carregar todas as páginas.'})
    }),400)
    return ()=>{clearTimeout(timer);controle.abort()}
  },[chave,filtro,compacto])
  const atual=estado?.chave===chave?estado:undefined
  return {resumo:atual?.resumo,itens:atual?.itens,erro:atual?.erro,lidos:atual?.lidos??0,repetir:()=>repetir(n=>n+1)}
}
