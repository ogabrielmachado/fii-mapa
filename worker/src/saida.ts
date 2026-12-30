// O Access encerra a sessão. As abas apenas descartam a visualização local.
export async function protegerHistorico(resposta:Response, nonce:string) {
  const script = `<script nonce="${nonce}">
  (() => {
    const ocultar = () => { document.documentElement.style.visibility = 'hidden' }
    addEventListener('pagehide', e => { if (e.persisted) ocultar() })
    addEventListener('pageshow', e => {
      if (e.persisted) {
        ocultar()
        location.replace(location.pathname + location.search)
      }
    })
    let canal, descartado = false
    const chave = 'mapafiis:admin:saida'
    function descartar() {
      if (descartado) return
      descartado = true
      ocultar()
      const limpar = () => {
        const link = document.createElement('a')
        link.href = '/admin'
        link.textContent = 'Acessar o painel novamente'
        document.body.replaceChildren('Saída solicitada. ', link)
        document.documentElement.style.visibility = ''
      }
      if (document.readyState === 'loading') addEventListener('DOMContentLoaded', limpar, {once:true})
      else limpar()
    }
    try {
      canal = new BroadcastChannel('mapafiis-admin')
      canal.onmessage = e => { if (e.data === 'sair') descartar() }
    } catch { /* O evento storage também sincroniza navegadores sem canal. */ }
    addEventListener('storage', e => {
      if (e.key === chave && e.newValue === 'sair') descartar()
    })
    function sair(e) {
      if (!e.target.closest?.('a[href="/cdn-cgi/access/logout"]')) return
      try { canal?.postMessage('sair') } catch {}
      try {
        localStorage.setItem(chave, 'sair')
        localStorage.removeItem(chave)
      } catch { /* Armazenamento bloqueado pelo navegador. */ }
      // Preservar a navegação nativa, inclusive quando o link abre em outra aba.
      ocultar()
      setTimeout(descartar, 0)
    }
    document.addEventListener('click', sair)
    document.addEventListener('auxclick', e => { if (e.button === 1) sair(e) })
  })()
  </script>`
  const html = (await resposta.text()).replace('</head>', () => script + '</head>')
  const headers = new Headers(resposta.headers)
  headers.delete('content-length')
  return new Response(html, {status:resposta.status, headers})
}
