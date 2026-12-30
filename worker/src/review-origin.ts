export type OrigemRevisao={OCI_HISTORICO?:Fetcher,REVISAO_PKCS8?:string}

export async function consultar<T>(env:OrigemRevisao,pedido:Record<string,unknown>,aceitar?:number){
  if(!env.OCI_HISTORICO || !env.REVISAO_PKCS8) throw Error('Origem indisponível')
  const chave=await crypto.subtle.importKey('pkcs8',
    Uint8Array.from(atob(env.REVISAO_PKCS8),c=>c.charCodeAt(0)),{name:'Ed25519'},false,['sign'])
  const body=JSON.stringify({...pedido,ts:Math.floor(Date.now()/1000)})
  const assinatura=await crypto.subtle.sign('Ed25519',chave,new TextEncoder().encode(body))
  const r=await env.OCI_HISTORICO.fetch('http://localhost:8789/administracao',{
    method:'POST',body,redirect:'manual',signal:AbortSignal.timeout(5000),
    headers:{'Content-Type':'application/json','X-Mapa-Assinatura':btoa(String.fromCharCode(...new Uint8Array(assinatura)))}
  })
  if(r.status===aceitar)return null
  if(r.status!==200)throw Error('Revisão indisponível')
  const dados=await r.json<T>()
  if(!dados)throw Error('Resposta inválida')
  return dados
}
