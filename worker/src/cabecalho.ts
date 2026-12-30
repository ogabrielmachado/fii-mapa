import {html} from 'hono/html'

export const estiloCabecalho = html`
  header{display:flex;align-items:center;gap:20px;padding:16px 3%;background:white;border-bottom:1px solid #dce4eb}
  header a{color:#00694f;font-weight:600;text-decoration:none}
  header a:hover{text-decoration:underline}
  header .marca{display:flex;align-items:center;gap:10px;margin-right:auto;color:#10203b;font-size:23px;font-weight:700;letter-spacing:-1px}
  header small{padding:5px 10px;background:#dcf8ee;color:#006249;border-radius:8px;font-size:12.5px;font-weight:650}
  @media(max-width:730px){
    header{flex-wrap:wrap;gap:12px;font-size:14px}
    header small{order:4;width:100%;text-align:center}
    header .marca{font-size:19px}
  }
`

export const cabecalho = html`<header>
    <a class="marca" href="/admin"><svg width="40" height="34" viewBox="0 0 40 34" aria-hidden="true">
      <path fill="#00966d" d="M0 10 10 4v24L0 34zM20 8 31 1v25l-11 6z"/>
      <path fill="#00664e" d="M10 4 20 8v24l-10-4zM31 1l9 5v24l-9-4z"/>
      <path fill="white" d="M16 16l11-6v18l-7 4-4-2z"/>
      <path stroke="#00966d" stroke-width="2" d="M19 17v3m4-5v3m-4 4v3m4-5v3"/>
    </svg>Mapa FIIs</a><small>Administração · mapafiis.com</small>
    <a href="/">Ver mapa</a><a href="/cdn-cgi/access/logout">Sair</a></header>`
