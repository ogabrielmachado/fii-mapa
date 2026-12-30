// O identificador público do widget não concede acesso. A chave privada fica no Worker.
const sitekey='0x4AAAAAAHG3lge3qva6_2fV'
type Turnstile={
  render:(el:HTMLElement,opts:Record<string,unknown>)=>string
  remove:(id:string)=>void
}
declare global {interface Window {turnstile?:Turnstile}}

let pendente:Promise<void>|undefined
let geracao=0

function verificar(){
  return new Promise<void>((resolve,reject)=>{
    const painel=document.createElement('dialog')
    painel.className='confirmarAcesso'
    painel.setAttribute('aria-label','Verificação de acesso')
    const titulo=document.createElement('strong')
    titulo.textContent='Mapa FIIs'
    const mensagem=document.createElement('p')
    mensagem.setAttribute('role','status')
    mensagem.textContent='Verificando seu acesso…'
    const caixa=document.createElement('div')
    const fechar=document.createElement('button')
    fechar.textContent='Cancelar'
    painel.append(titulo,mensagem,caixa,fechar)
    document.body.append(painel)
    painel.showModal()
    let id:string|undefined
    let encerrado=false
    const script=document.createElement('script')
    const prazo=setTimeout(()=>finalizar(false),120000)
    function finalizar(ok:boolean){
      if(encerrado)return
      encerrado=true
      clearTimeout(prazo)
      if(id)window.turnstile?.remove(id)
      if(!window.turnstile)script.remove()
      painel.close()
      painel.remove()
      if(ok){geracao++;resolve()}
      else reject(Error('Verificação incompleta'))
    }
    painel.oncancel=fechar.onclick=()=>finalizar(false)
    function abrir(){
      if(encerrado)return
      try{
        id=window.turnstile!.render(caixa,{
          sitekey,action:'consultar',language:'pt-br',size:caixa.clientWidth<300?'compact':'flexible',theme:'light',
          callback:async(token:string)=>{
            if(encerrado)return
            try{
              const resposta=await fetch('/api/sessao',{method:'POST',mode:'same-origin',
                headers:{'X-Mapa-Fiis':'v2','X-Turnstile-Token':token},signal:AbortSignal.timeout(12000)})
              finalizar(resposta.status===204)
            }catch{finalizar(false)}
          },
          'error-callback':()=>{finalizar(false);return true},
          'expired-callback':()=>finalizar(false)
        })
      }catch{finalizar(false)}
    }
    if(window.turnstile)abrir()
    else{
      script.src='https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
      script.onload=abrir
      script.onerror=()=>finalizar(false)
      document.head.append(script)
    }
  })
}

export async function consultar(url:string,signal:AbortSignal){
  const enviar=()=>fetch(url,{mode:'same-origin',headers:{'X-Mapa-Fiis':'v2'},
    signal:AbortSignal.any([signal,AbortSignal.timeout(20000)])})
  const inicio=geracao
  if(pendente)await pendente
  signal.throwIfAborted()
  const resposta=await enviar()
  if(resposta.status!==401)return resposta
  signal.throwIfAborted()
  if(inicio===geracao){
    pendente??=verificar().finally(()=>{pendente=undefined})
    await pendente
  }
  signal.throwIfAborted()
  return enviar()
}
