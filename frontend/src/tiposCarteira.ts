type Imovel = {
  id: number
  descricao: string
  endereco: string
  tipo: string
  area_m2: number
  lat: number
  lon: number
  cidade: string
  estado: string
}

type Historico = {
  com_area: number
  revisao: number
  data_referencia: string
  total_imoveis: number
  area_total: number | null
}

type FundoDetalhe = {
  cnpj: string
  nome: string
  total_imoveis: number
  area_total: number | null
  total_estados: number
  total_tipos: number
}

export type Carteira = FundoDetalhe & {
  ticker:string|null
  segmento:string
  referencia:string
  historico:Historico[]
  carteira:Imovel[]
}
