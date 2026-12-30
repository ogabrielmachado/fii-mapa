import {Link} from 'react-router-dom'
import {useLocalizados} from './api'
import {data,fundoUrl} from './Catalogo'
import type {Item} from './Mapa'

export function MesmoPonto({origem}:{origem:Item}){
  const lat=origem.lat!,lon=origem.lon!,margem=0.0000001
  const bbox=[lon-margem,lat-margem,lon+margem,lat+margem].map(n=>n.toFixed(9)).join(',')
  const {itens,erro,repetir}=useLocalizados<Item>(new URLSearchParams({localizados:'1',bbox}).toString())
  if(erro)return <p role="alert">Não foi possível consultar o ponto. <button onClick={repetir}>Tentar novamente</button></p>
  if(!itens)return <p role="status">Consultando outros registros neste ponto…</p>
  const exatos=itens.filter(i=>i.lat===lat && i.lon===lon)
  if(!exatos.some(i=>i.id===origem.id && i.cnpj===origem.cnpj))
    return <p role="status">O registro não foi encontrado neste ponto. Atualize a página para conferir a localização.</p>
  const grupos=new Map<string,Item[]>()
  for(const i of exatos){
    if(i.id===origem.id)continue
    if(!grupos.has(i.cnpj))grupos.set(i.cnpj,[])
    grupos.get(i.cnpj)!.push(i)
  }
  if(!grupos.size)return <p>Nenhum outro registro com estas coordenadas.</p>
  return <div className="mesmoPonto">
    <h2>Outros registros neste ponto</h2>
    <p>Coordenadas iguais podem indicar unidades ou empreendimentos diferentes. A coincidência não comprova propriedade compartilhada.</p>
    {[...grupos].map(([cnpj,lista])=>{
      const f=lista[0]
      const params=new URLSearchParams([['f',origem.cnpj],['f',cnpj]])
      return <div className="grupoPonto" key={cnpj}>
        <div><Link to={fundoUrl(f)}><b>{f.ticker || cnpj}</b></Link>
          {cnpj===origem.cnpj ? <span>Mesmo fundo</span> :
            <Link to={'/comparar?'+params}>Comparar fundos →</Link>}
        </div>
        {lista.map(i=><Link key={i.id} to={'/imovel/'+i.id}>
          <strong>{i.nome || 'Sem nome informado'} →</strong>
          <span>{i.endereco || 'Endereço ausente'}</span>
          <span>CVM · {data(i.referencia)} · {i.area==null?'Área não informada':i.area.toLocaleString('pt-BR')+' m²'}</span>
        </Link>)}
      </div>
    })}
  </div>
}
