type Informe = {referencia:string, carteira:{tipo:string}[]}

export function composicao(fundos:Informe[]){
  const totais=new Map<string,number>()
  const colunas=fundos.map(f=>{
    const contagem=new Map<string,number>()
    for(const registro of f.carteira){
      const tipo=registro.tipo?.trim() || 'Sem tipo informado'
      contagem.set(tipo,(contagem.get(tipo) ?? 0)+1)
      totais.set(tipo,(totais.get(tipo) ?? 0)+1)
    }
    return {contagem,total:f.carteira.length}
  })
  const tipos=[...totais].sort(([a,x],[b,y])=>y-x || a.localeCompare(b,'pt-BR')).map(([tipo])=>tipo)
  return {tipos,colunas,datasDistintas:new Set(fundos.map(f=>f.referencia).filter(Boolean)).size>1}
}
