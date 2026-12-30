const contagens=['fundos','com_ativos','registros','enderecos','invalidos','compartilhados',
  'repeticoes','sem_area','historico','periodos_sem_imoveis'] as const
type Resumo=Record<typeof contagens[number],number> & {publicado:string,top3_pct:number}
type Operacao=Resumo & {localizados:number,pendentes:number,falhas:number}

export function indicadores(servico:Fetcher|undefined,rota:'saude'):Promise<Resumo>
export function indicadores(servico:Fetcher|undefined,rota:'indicadores'):Promise<Operacao>
export async function indicadores(servico:Fetcher|undefined,rota:'saude'|'indicadores'){
  if(!servico) throw Error('Origem ausente')
  const res=await servico.fetch('http://localhost:8789/'+rota,
    {redirect:'manual',signal:AbortSignal.timeout(4000)})
  if(res.status!==200) throw Error('Origem indisponível')
  const d=await res.json<Operacao>()
  const campos=rota==='saude'?contagens:[...contagens,'localizados','pendentes','falhas'] as const
  if(!d || Object.keys(d).length!==campos.length+2 ||
    typeof d.publicado!=='string' || !/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(d.publicado) ||
    campos.some(k=>!Number.isSafeInteger(d[k]) || d[k]<0) ||
    !Number.isFinite(d.top3_pct) || d.registros===0 || d.invalidos>d.registros ||
    (rota==='indicadores' && d.localizados+d.pendentes>d.registros))
    throw Error('Indicadores inválidos')
  return d
}
