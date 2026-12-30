import {serieValida} from './historico'

type Linha=Record<string,unknown>
type Ficha=Linha & {carteira:Linha[],historico:Linha[]}

export async function fundoOCI(servico:Fetcher,id:string){
  if(!/^[a-z0-9]{4,12}$/i.test(id) && !/^\d{2}\.\d{3}\.\d{3}[/]\d{4}-\d{2}$/.test(id)) return 'invalido'
  try{
    const res=await servico.fetch('http://localhost:8789/fundo/'+encodeURIComponent(id),
      {redirect:'manual',signal:AbortSignal.timeout(4000)})
    if(res.status===404) return 'ausente'
    if(res.status===409) return 'ambiguo'
    if(res.status!==200) return null
    const ficha=await res.json<Ficha>()
    const {carteira,historico,...dados}=ficha
    if(!serieValida(historico)||!Array.isArray(carteira)) return null
    const textos=['carga','cnpj','referencia','nome','isin','bolsa','segmento','administrador','ticker']
    if(Object.keys(dados).length!==10 || textos.some(k=>typeof dados[k]!=='string' &&
      !(dados[k]===null && ['ticker','isin','segmento','administrador','bolsa'].includes(k)))) return null
    const ultimo=historico[historico.length-1]
    if((dados.cnpj!==id && dados.ticker!==id.toUpperCase()) ||
       ultimo.data_referencia!==dados.referencia || ultimo.revisao!==dados.revisao ||
       ultimo.total_imoveis!==carteira.length) return null
    const ids=new Set()
    for(const item of carteira){
      const {id,lat,lon,area_m2}=item
      if(Object.keys(item).length!==8 || typeof id!=='string'||!id||ids.has(id) ||
        item.cnpj_fundo!==dados.cnpj || (area_m2!==null && !Number.isFinite(area_m2)) ||
        ['descricao','endereco','tipo'].some(k=>item[k]!==null && typeof item[k]!=='string') ||
        !((lat===null && lon===null) || (typeof lat==='number' && typeof lon==='number' &&
          lat>=-34 && lat<=6 && lon>=-74 && lon<=-28))) return null
      ids.add(id)
    }
    return {dados,carteira,historico,ultimo}
  }catch{
    return null
  }
}
