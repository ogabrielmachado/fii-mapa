type Linha = Record<string,unknown>
type Filtros = {carga?:string,bbox:number[],pagina:number,ticker:string,tipo:string,q:string}

export function limites(valor:string|undefined){
  if(valor===undefined) return [-180,-90,180,90]
  const partes=valor.split(',')
  if(partes.length!==4 || partes.some(v=>! /^-?\d+(\.\d+)?$/.test(v))) return null
  const [o,s,l,n]=partes.map(Number)
  return o>=-180 && o<l && l<=180 && s>=-90 && s<n && n<=90 ? [o,s,l,n] : null
}

export async function mapaOCI(servico:Fetcher,filtros:Filtros){
  try {
    const body=JSON.stringify(filtros)
    const res=await servico.fetch('http://localhost:8789/mapa',{
      method:'POST',body,headers:{'Content-Type':'application/json'},
      redirect:'manual',signal:AbortSignal.timeout(4000)
    })
    if(res.status===409 && filtros.carga) return "desatualizado"
    if(res.status!==200) return null
    const linhas=await res.json<Linha[]>()
    return validarImoveis(linhas,filtros,false)
  } catch {
    return null
  }
}

export function validarImoveis(linhas:Linha[],filtros:Pick<Filtros,'bbox'|'ticker'|'tipo'>,geral:boolean){
    if(!Array.isArray(linhas)||linhas.length>31) return null
    const [o,s,l,n]=filtros.bbox
    const ids=new Set<string>()
    const textos=['id','nome','endereco','tipo','qualidade','cnpj','fundo','referencia','segmento']
    const campos=[...textos,'ticker','precisao','area','lat','lon']
    for(const item of linhas){
      if(!item || Object.keys(item).length!==campos.length ||
        campos.some(k=>!Object.hasOwn(item,k)) ||
        textos.some(k=>typeof item[k]!=='string') ||
        ['ticker','precisao'].some(k=>item[k]!==null && typeof item[k]!=='string') ||
        (item.area!==null && !Number.isFinite(item.area))) return null
      const {id,lat,lon}=item
      if(typeof id!=='string'||!id||ids.has(id)||
        !((geral && lat===null && lon===null) ||
          (typeof lat==='number' && typeof lon==='number' && lat>=s && lat<=n && lon>=o && lon<=l)) ||
        (filtros.ticker && item.ticker!==filtros.ticker.toUpperCase()) ||
        (filtros.tipo && item.tipo!==filtros.tipo)) return null
      ids.add(id)
    }
    return linhas
}

export async function pontosOCI(servico:Fetcher,filtros:Omit<Filtros,'pagina'|'carga'>){
  try {
    const res=await servico.fetch('http://localhost:8789/pontos',{
      method:'POST',body:JSON.stringify(filtros),headers:{'Content-Type':'application/json'},
      redirect:'manual',signal:AbortSignal.timeout(4000)
    })
    if(res.status===422) return 'excesso'
    if(res.status!==200) return null
    const {carga,pontos}=await res.json<Linha>()
    if(typeof carga!=='string'||!/^[a-f0-9]{64}$/.test(carga)||
       !Array.isArray(pontos)||pontos.length>900) return null
    const [o,s,l,n]=filtros.bbox
    const vistos=new Set<string>()
    let total=0
    for(const p of pontos){
      const {lat,lon,registros}=p
      if(Object.keys(p).length!==3||!Number.isFinite(lat)||!Number.isFinite(lon)||
         lat<s||lat>n||lon<o||lon>l||!Number.isSafeInteger(registros)||registros<1) return null
      const chave=lat+','+lon
      total+=registros
      if(vistos.has(chave)||!Number.isSafeInteger(total)) return null
      vistos.add(chave)
    }
    return {carga,pontos,total}
  } catch {
    return null
  }
}
