// Ilustrações do segmento declarado pelo fundo, sem representar um imóvel específico.
function categoria(nome:string){
  if(/escritório/i.test(nome))return 'torres'
  if(/logístic|industrial/i.test(nome))return 'galpao'
  if(/shopping|varejo/i.test(nome))return 'lojas'
  if(/residencial/i.test(nome))return 'moradia'
  return 'cidade'
}

export function Segmento({nome}:{nome:string}){
  const tipo=categoria(nome)
  return <svg className={'segmento '+tipo} viewBox="0 0 100 84" aria-hidden="true">
    <circle cx="76" cy="19" r="10" fill="#fff" opacity=".85"/>
    <path fill="currentColor" opacity=".14" d="M0 70V45h10V32h13v18h34V38h16v8h10V30h11v10h6v30Z"/>
    <path d="M0 70h100v14H0z" fill="currentColor" opacity=".22"/>
    <g fill="currentColor">
      {tipo==='galpao'||tipo==='lojas'?<>
        <path d="M12 70V38l27-14 49 10v36Z"/>
        <path fill="white" opacity=".8" d="M12 39l27-13 26 13v31H12Z"/>
        <path d="M19 70V47h17v23zm23 0V47h17v23z"/>
        <path stroke="white" strokeWidth="3" d="M71 46h12m-12 7h12m-12 7h12"/>
        {tipo==='lojas' && <path stroke="#ffbb51" strokeWidth="9" d="M10 43h57"/>}
      </>:<>
        <path d="M22 70V22l28-11 18 9v50Z"/>
        <path fill="white" opacity=".28" d="M50 11v59H22V22Z"/>
        {[26,34,42,50,58].map(y=><path key={y} d={`M27 ${y}l19 -5m9 0l9 4`} stroke="white" opacity=".86" strokeWidth="3"/>)}
        <path d="M52 70V42l21-6 13 6v28Z" fill="white"/>
        <path d="M73 36l13 6v28H73Z" opacity=".7"/>
        <path d="M56 47l13-3m-13 10l13-3m-13 10l13-3" stroke="currentColor" strokeWidth="3"/>
        {tipo==='moradia' && <path d="M48 43l20-18 22 18Z"/>}
      </>}
      <path d="M4 70h92" stroke="currentColor" strokeWidth="2"/>
    </g>
    {[12,91].map(x=><g key={x}><path d={`M${x} 70v-13`} stroke="#216248" strokeWidth="2"/>
      <ellipse cx={x} cy="56" rx="6" ry="10" fill="#54a978"/></g>)}
  </svg>
}

export function RotuloSegmento({nome}:{nome:string}){
  return <span className={'segmento rotuloSegmento '+categoria(nome)}>{nome || 'Sem segmento'}</span>
}
