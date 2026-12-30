import catalogo from './municipios.json'

const nomes:Record<string,string|null> = catalogo
const cep = /\b(?:cep[.: ]*)?\d{2}\.?\d{3}[ -]?\d{3}\b/g
const via = /^(?:r|rua|av|avenida|al|alameda|estrada|travessa|praca|praia|largo|via)\.? +/
const numero = /(?:, *| +)(?:n(?:[.º°ªo]+|umero)? *)?(\d{1,3}\.\d{3}|\d{1,6})(?=$|[, ])/


// Apenas um aviso no painel. A decisão e a localização continuam manuais.
export function municipioSugerido(chave:string){
  if(!chave || chave.length>600)return null
  const texto=chave.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'')
    .replace(/[–—]/g,'-').replace(/\s+/g,' ').trim()
  if((texto.match(cep)?.length??0)>1)return null
  const partes=texto.replace(cep,'').replace(/[, .-]+$/,'').split(/ *, *| +- +/)
  const cidade=partes.pop()!
  if(!partes.length || !Object.hasOwn(nomes,cidade) || !nomes[cidade])return null
  if(partes.slice(1).some(p=>Object.hasOwn(nomes,p)))return null
  const frente=partes.join(', ')
  if(!via.test(frente) || /\b(?:km|esquina|rodovia|sem numero|s\/n|quadra|lote)\b/.test(frente))return null
  const rua=frente.replace(via,'')
  const m=numero.exec(rua)
  if(!m || !Number(m[1].replace('.','')) || !m.index)return null
  const nome=rua.slice(0,m.index)
  if(!/[a-z]/.test(nome) || (/\d$/.test(nome) && rua[m.index]!==','))return null
  const resto=rua.slice(m.index+m[0].length).replace(/^[ ,]+/,'')
  if(resto.startsWith('-') || nome.includes(',') || /\b(?:sala|bloco|apto|loja|torre|andar|cep)$/.test(nome))return null
  if(/^(?:\d|[a-z]$|de |do |da |ate |(?:e|a|ou) \d|n[º°.]? *\d)/.test(resto))return null
  if(/\b(?:rua|avenida|alameda|estrada|av\.) /.test(rua))return null
  return nomes[cidade]
}
