// Sinais para revisão humana. Não alteram a chave, as coordenadas ou a elegibilidade do ETL.
export function alertasEndereco(chave:string){
  const avisos:string[]=[]
  const texto=chave.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'')
    .replace(/\s+/g,' ').trim()
  // Alguns informes concatenam a metragem ao endereço. A fração de 23.000,00
  // não é um campo de número do imóvel.
  const semArea=texto.replace(/area *\(m[²2]\) *: *[\d.]+(?:,\d+)?/g,' ')
  if(semArea!==texto)avisos.push('Metragem no campo de endereço')
  const campos=semArea.split(/[,;]| [–—-] /).map(p=>p.trim())
  if(campos.some(p=>/^s\.? *n[.º°]*$/.test(p)) ||
     /\b(?:s *\/ *n|sem n(?:umero)?)(?=[.º°\s,;/-]|$)/.test(texto))
    avisos.push('Indicação de endereço sem número')
  if(campos.some(p=>/^(?:nao (?:informad[oa]|declarad[oa])|ignorado|n\/?a)\.?$/.test(p)))
    avisos.push('Campo não informado')
  if(campos.some(p=>/^(?:n(?:[.º°o]+|umero) *)?0{1,6}$/.test(p)))
    avisos.push('Campo preenchido apenas com zero')
  const ceps=new Set(Array.from(semArea.matchAll(/\b(\d{2})\.?(\d{3})[ -]?(\d{3})\b/g),
    m=>m[1]+m[2]+m[3]))
  if(ceps.size>1)avisos.push('CEPs diferentes no mesmo endereço')
  if(ceps.has('00000000'))avisos.push('CEP preenchido com zeros')
  return avisos
}
