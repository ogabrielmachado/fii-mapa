// Cada âncora permanece na coordenada original. Em caso de empate,
// prevalece o primeiro grupo criado, independentemente da ordem das células.
export function agrupar<T extends {lat:number|null,lon:number|null}>(
  locais:Map<string,T[]>, projetar:(p:[number,number])=>{x:number,y:number}
){
  const raio=46
  const grupos:{x:number,y:number,chave:string,posicao:[number,number],itens:T[],quantidade:number}[]=[]
  const grade=new Map<string,number[]>()
  for(const [chave,itens] of locais){
    const posicao:[number,number]=[itens[0].lat!,itens[0].lon!]
    const {x,y}=projetar(posicao)
    const col=Math.floor(x/raio), linha=Math.floor(y/raio)
    let indice=grupos.length
    for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
      const celula=grade.get((col+i)+','+(linha+j))
      if(!celula)continue
      for(const k of celula){
        const g=grupos[k]
        if(k<indice && (x-g.x)**2+(y-g.y)**2<raio**2)indice=k
      }
    }
    const vizinho=grupos[indice]
    if(vizinho){
      vizinho.itens.push(...itens)
      vizinho.quantidade++
    }else{
      const id=col+','+linha
      const indices=grade.get(id)??[]
      indices.push(indice)
      grade.set(id,indices)
      grupos.push({x,y,chave,posicao,itens:[...itens],quantidade:1})
    }
  }
  return grupos
}
