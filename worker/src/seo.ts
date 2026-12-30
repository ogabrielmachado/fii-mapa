import {descricoes, paginas, titulos} from '../../frontend/src/metadados'

const site = 'https://mapafiis.com'
const publicas = new Map<string, readonly [string,string]>()
for (const chave of ['', 'fundos', 'comparar']) {
  publicas.set('/'+chave, [titulos[chave], descricoes[chave]])
}
for (const [chave, [,titulo,descricao]] of Object.entries(paginas)) {
  publicas.set('/'+chave, [titulo, descricao])
}

declare const INDEXAR_PORTAL: boolean
export function lancamento(url: URL) {
  return typeof INDEXAR_PORTAL !== 'undefined' && INDEXAR_PORTAL === true && url.origin === site
}

export const robots = `User-agent: *
Disallow: /api
Disallow: /admin

Sitemap: ${site}/sitemap.xml
`
export function sitemap() {
  const urls = Array.from(publicas.keys(), path=>`<url><loc>${site}${path}</loc></url>`)
  return new Response(`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls.join('')}</urlset>`,
    {headers:{'Content-Type':'application/xml; charset=utf-8'}})
}

export function indexavel(url: URL, resposta: Response) {
  const meta = publicas.get(url.pathname)
  if (!lancamento(url) || !meta || url.search || resposta.status !== 200 ||
      !resposta.headers.get('Content-Type')?.startsWith('text/html')) return
  const urlPagina=site+url.pathname
  const titulo=meta[0]+' · Mapa FIIs'
  const dados={
    '@context':'https://schema.org', '@type':url.pathname==='/'?'WebSite':'WebPage',
    name:url.pathname==='/'?'Mapa FIIs':titulo, url:urlPagina,
    description:meta[1], inLanguage:'pt-BR'
  }
  const tags={
    'og:type':'website','og:locale':'pt_BR','og:site_name':'Mapa FIIs',
    'og:title':titulo,'og:description':meta[1],'og:url':urlPagina,
    'og:image':site+'/marca/mapa-fiis-512.png','og:image:alt':'Símbolo do Mapa FIIs',
    'og:image:width':'512','og:image:height':'512'
  }
  const html = new HTMLRewriter()
    .on('title',{element(el){el.setInnerContent(titulo)}})
    .on('meta[name="description"]',{element(el){el.setAttribute('content',meta[1])}})
    .on('meta[name="robots"]',{element(el){el.setAttribute('content','index, follow')}})
    .on('head',{element(el){
      for(const [property,value] of Object.entries(tags)){
        const content=value.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;')
        el.append(`<meta property="${property}" content="${content}">`,{html:true})
      }
      const json=JSON.stringify(dados).replaceAll('<','\\u003c')
      el.append(`<script type="application/ld+json">${json}</script>`,{html:true})
      el.append(`<link data-canonica-inicial rel="canonical" href="${site}${url.pathname}">`,{html:true})
    }})
    .transform(resposta)
  return html
}
