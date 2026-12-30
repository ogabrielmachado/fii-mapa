type Linha = Record<string,unknown>

function valida(r: Linha) {
  return r && typeof r.data_referencia==='string' && /^\d{4}-\d{2}-\d{2}$/.test(r.data_referencia)
    && Number.isInteger(r.revisao) && Number.isInteger(r.total_imoveis)
    && Number.isInteger(r.com_area) && (r.area_total===null || Number.isFinite(r.area_total))
}

export async function consultarOCI(servico:Fetcher,id:string){
  return servico.fetch('http://localhost:8789/historico/'+encodeURIComponent(id),
    {redirect:'manual',signal:AbortSignal.timeout(4000)})
}

// Nunca misturar cargas. Só aceitar uma série completa, com a mesma versão recente.
export async function ampliar(servico:Fetcher|undefined,cnpj:string,local:Linha[]){
  if(!servico || !local.length) return local
  try {
    const res=await consultarOCI(servico,cnpj)
    if(res.status!==200) return local
    const serie=await res.json<Linha[]>()
    if(!Array.isArray(serie) || serie.length<local.length ||
      !serie.every((r,i)=>valida(r) && (!i || String(serie[i-1].data_referencia)<String(r.data_referencia)))) return local
    const inicio=serie.length-local.length
    const iguais=local.every((r,i)=>{
      const s=serie[inicio+i]
      return r.data_referencia===s.data_referencia && r.revisao===s.revisao &&
        r.total_imoveis===s.total_imoveis && r.com_area===s.com_area &&
        (r.area_total===s.area_total || (typeof r.area_total==='number' && typeof s.area_total==='number' &&
          Math.abs(r.area_total-s.area_total)<=0.00001))
    })
    return iguais ? serie : local
  } catch {
    return local
  }
}

export function serieValida(serie: Linha[]){
  return Array.isArray(serie) && serie.length>0 &&
    serie.every((r,i)=>valida(r) && Object.keys(r).length===5 &&
      Number(r.com_area)>=0 && Number(r.com_area)<=Number(r.total_imoveis) &&
      (!i || String(serie[i-1].data_referencia)<String(r.data_referencia)))
}
