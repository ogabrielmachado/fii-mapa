import {validarImoveis} from './mapa'
type Linha=Record<string,unknown>
type Consulta={rota:'fundos',q:string}|{rota:'tipos'}|{rota:'detalhe',id:string}|
  {rota:'imoveis',pagina:number,ticker:string,tipo:string,q:string}

export async function catalogo(servico:Fetcher|undefined,consulta:Consulta){
  if(!servico) return null
  try{
    const res=await servico.fetch('http://localhost:8789/catalogo',{
      method:'POST',redirect:'manual',signal:AbortSignal.timeout(4000),
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({bbox:[-180,-90,180,90],pagina:1,...consulta})
    })
    if(res.status!==200) return null
    const dados=await res.json<Linha[]>()
    if(!Array.isArray(dados)) return null
    if(consulta.rota==='imoveis'||consulta.rota==='detalhe'){
      if(consulta.rota==='detalhe' && (dados.length>1 || (dados.length && dados[0].id!==consulta.id))) return null
      const filtros=consulta.rota==='imoveis'?consulta:{ticker:'',tipo:''}
      return validarImoveis(dados,{bbox:[-74,-34,-28,6],...filtros},true)
    }
    if(consulta.rota==='fundos' && dados.length>40) return null
    const campos=consulta.rota==='tipos'?['tipo']:['cnpj','nome','ticker','segmento','bolsa','referencia']
    const ids=new Set()
    for(const item of dados){
      if(!item || Object.keys(item).length!==campos.length ||
        campos.some(k=>!Object.hasOwn(item,k) ||
          (typeof item[k]!=='string' && !(k==='ticker' && item[k]===null)))) return null
      const id=consulta.rota==='tipos'?item.tipo:item.cnpj
      if(!id || ids.has(id)) return null
      ids.add(id)
    }
    return dados
  }catch{
    return null
  }
}
