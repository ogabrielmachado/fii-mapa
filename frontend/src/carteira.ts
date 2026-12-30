import type {Perfil} from './Perfis'
import type {Item} from './Mapa'

export type Posicao={cnpj:string,centavos:number}
export const chave='mapafiis:v2:carteira'

export function lerPosicoes():Posicao[]{
  try{
    const lista=JSON.parse(localStorage.getItem(chave) || '[]')
    if(!Array.isArray(lista))return []
    const ids=new Set<string>()
    return lista.filter(i=>{
      if(!i || typeof i.cnpj!=='string' || !/^\d{2}\.\d{3}\.\d{3}\/\d{4}-\d{2}$/.test(i.cnpj) ||
        ids.has(i.cnpj) || !Number.isSafeInteger(i.centavos) || i.centavos<=0)return false
      ids.add(i.cnpj)
      return true
    })
  }catch{return []}
}

export function centavos(entrada:string){
  const texto=entrada.trim().replace(/^R\$\s*/,'')
  if(!/^(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,2})?$/.test(texto) && !/^\d+\.\d{1,2}$/.test(texto))return 0
  const normal=texto.includes(',') || /\.\d{3}$/.test(texto)?texto.replaceAll('.','').replace(',','.'):texto
  const [reais,fracao='']=normal.split('.')
  const valor=Number(reais+fracao.padEnd(2,'0'))
  return Number.isSafeInteger(valor)?valor:0
}

export const dinheiro=(n:number)=>(n/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'})
export const peso=(n:number,total:number)=>(n/total).toLocaleString('pt-BR',{style:'percent',maximumFractionDigits:2})

export function registros(f:Perfil,lista=f.carteira):Item[]{
  return lista.map(i=>({
    ...i,nome:i.descricao,area:i.area_m2,fundo:f.nome,cnpj:f.cnpj,ticker:f.ticker,segmento:f.segmento,
    bolsa:f.bolsa,referencia:f.referencia,precisao:'',qualidade:''
  }))
}
export function consolidar(posicoes:Posicao[],perfis:Record<string,Perfil|null>){
  const segmentos=new Map<string,number>()
  const itens:Item[]=[]
  let total=0,pendentes=0,falhas=0
  for(const {cnpj,centavos} of posicoes){
    const f=perfis[cnpj]
    total+=centavos
    const segmento=f?(f.segmento || 'Sem segmento'):f===null?'Indisponível':'Carregando'
    segmentos.set(segmento,(segmentos.get(segmento) || 0)+centavos)
    if(f)itens.push(...registros(f))
    else if(f===null)falhas++
    else pendentes++
  }
  return {total,itens,pendentes,falhas,grupos:[...segmentos].sort((a,b)=>b[1]-a[1])}
}

// A distribuição financeira usa todas as posições, mesmo quando falta um informe.
export function concentracao(posicoes:Posicao[]){
  const ordem=[...posicoes].sort((a,b)=>b.centavos-a.centavos)
  const total=ordem.reduce((s,p)=>s+p.centavos,0)
  const somaQuadrados=ordem.reduce((s,p)=>s+(p.centavos/total)**2,0)
  return {
    ordem,
    maiores:ordem.slice(0,3).reduce((s,p)=>s+p.centavos,0),
    efetivos:somaQuadrados ? 1/somaQuadrados : 0
  }
}

// Uma coincidência de coordenadas não comprova que o ativo é o mesmo.
export function cobertura(itens:Item[]){
  const locais=new Map<string,Set<string>>()
  let localizados=0
  for(const i of itens){
    if(i.lat==null || i.lon==null)continue
    localizados++
    const k=i.lat+','+i.lon
    const fundos=locais.get(k) ?? new Set<string>()
    fundos.add(i.cnpj)
    locais.set(k,fundos)
  }
  const comuns=new Set([...locais].filter(([,fundos])=>fundos.size>1).map(([k])=>k))
  return {localizados,locais:locais.size,comuns}
}
