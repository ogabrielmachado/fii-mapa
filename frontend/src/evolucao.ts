type Informe = {data_referencia:string,total_imoveis:number,com_area:number,area_total:number|null}

export function evolucao<T extends Informe>(historico:T[],limite:number,area:boolean){
  const informes=[...historico].sort((a,b)=>a.data_referencia.localeCompare(b.data_referencia))
    .slice(-limite).map(h=>({
      ...h,
      valor:area ? (h.com_area>0 ? h.area_total : null) : h.total_imoveis,
      parcial:area && h.com_area>0 && h.com_area<h.total_imoveis
    }))
  const inicio=informes[0],fim=informes.at(-1)
  const diferenca=informes.length>1 && inicio.valor!=null && fim?.valor!=null && !inicio.parcial && !fim.parcial
    ? fim.valor-inicio.valor : null
  return {informes,inicio,fim,diferenca}
}
