import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './index.css'
import { lazy, Suspense } from 'react'
function FalhaDeAbertura(){
  return <main role="alert">
    <p>Não foi possível abrir o mapa. Seus filtros continuam no endereço da página.</p>
    <button onClick={()=>location.reload()}>Tentar novamente</button>
  </main>
}

const App = lazy(() => import('./Explorar').catch(()=>{
      // Durante a publicação, o HTML pode apontar para um módulo já substituído.
      const chave='mapafiis:ultima-recarga'
      try {
        const agora=Date.now()
        if(agora-Number(sessionStorage.getItem(chave))>60000){
          sessionStorage.setItem(chave,String(agora))
          location.reload()
          return {default:()=> <p role="status">Reabrindo o mapa…</p>}
        }
      } catch {
        // Sem armazenamento de sessão, manter apenas a tentativa manual.
      }
      return {default:FalhaDeAbertura}
    }))

// A partir da montagem, o roteador mantém o link canônico.
document.querySelector('link[data-canonica-inicial]')?.remove()
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <Suspense fallback={<p role="status">Carregando…</p>}><App /></Suspense>
    </BrowserRouter>
  </StrictMode>
)
