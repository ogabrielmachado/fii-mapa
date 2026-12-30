// O módulo inicial pode faltar durante a propagação. Este trecho vai no HTML.
(() => {
  let falhou = false
  window.addEventListener('error', evento => {
    const alvo = evento.target
    if (falhou || !(alvo instanceof HTMLScriptElement) || alvo.type !== 'module' ||
        !alvo.src.startsWith(location.origin + '/assets/index-')) return
    falhou = true
    const chave = 'mapafiis:ultima-recarga'
    try {
      const agora = Date.now()
      if (agora - Number(sessionStorage.getItem(chave)) > 60000) {
        sessionStorage.setItem(chave, String(agora))
        setTimeout(() => location.reload(), 1200)
        return
      }
    } catch {
      // A navegação privada pode bloquear o armazenamento.
    }
    const avisar = () => {
      const raiz = document.getElementById('root')
      const aviso = document.createElement('main')
      aviso.setAttribute('role', 'alert')
      aviso.style.cssText = 'margin:12vh auto;padding:24px;max-width:440px;font:16px/1.5 system-ui;color:#163348'
      const titulo = document.createElement('h1')
      titulo.style.cssText = 'font-size:24px;margin:0 0 10px;color:#10203b'
      titulo.textContent = 'Não foi possível abrir o Mapa FIIs'
      aviso.append(titulo, 'Seus filtros continuam no endereço da página. Tente novamente em alguns instantes.')
      const tentar = document.createElement('button')
      tentar.textContent = 'Tentar novamente'
      tentar.style.cssText = 'display:block;margin-top:18px;padding:12px 18px;font:600 16px system-ui;color:white;background:#006854;border:0;border-radius:9px;cursor:pointer'
      tentar.onclick = () => location.reload()
      aviso.append(tentar)
      raiz.replaceChildren(aviso)
      tentar.focus()
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', avisar)
    else avisar()
  }, true)
})()
