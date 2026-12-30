import {Preferencias} from "./EspacoPublicidade"
import {Link, NavLink} from 'react-router-dom'
import './institucional.css'

export const fonteCvm='https://dados.cvm.gov.br/dataset/fii-doc-inf_trimestral'
const email='contato@mapafiis.com'
const responsavel='Gabriel Flauzino Machado'

function Canal(){
  return <p>Responsável pelo site · {responsavel}<br/><a href={'mailto:'+email}>{email}</a></p>
}

import {paginas} from './metadados'
export {paginas}
type Pagina = keyof typeof paginas
export const rotas = Object.keys(paginas) as Pagina[]

function Sobre(){
  return <>
    <p>O Mapa FIIs é um projeto independente para quem quer entender onde estão os imóveis declarados pelos fundos de investimento imobiliário brasileiros.</p>
    <h2>Comece por uma pergunta</h2>
    <div className="atalhosInfo">
      <Link to="/">Quais imóveis aparecem na minha região? <span>Explorar o mapa →</span></Link>
      <Link to="/fundos">O que um fundo declarou à CVM? <span>Buscar fundos →</span></Link>
      <Link to="/comparar">Como variam as áreas e os tipos de imóvel? <span>Comparar fundos →</span></Link>
    </div>
    <h2>De onde vêm os dados?</h2>
    <p>Usamos os <a href={fonteCvm}>informes trimestrais publicados pela CVM</a>. A data de referência na ficha indica o período declarado. Uma compra ou venda recente pode ainda não aparecer.</p>
    <p>O Mapa FIIs não representa a CVM nem os fundos exibidos. Consulte a <Link to="/metodologia">metodologia</Link> antes de interpretar os pontos.</p>
  </>
}

function Metodo(){
  return <>
    <p>O ponto de partida é o endereço informado pelo fundo. Preservamos o texto original e preparamos uma versão para a busca geográfica.</p>
    <h2>1. Identificação do endereço</h2>
    <p>Procuramos logradouro, número, município e UF. Endereços incompletos, trechos de rodovia ou CEPs conflitantes podem ficar fora da consulta automática.</p>
    <h2>2. Conferência das coordenadas</h2>
    <p>Consultamos a <a href="https://www.geoapify.com/">Geoapify</a> com base em dados do <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>. Conferimos a correspondência dos campos e a precisão retornada. Também há revisão manual.</p>
    <p>Sem uma localização confirmada, o registro pode aparecer apenas na lista. Mesmo um ponto localizado pode indicar a entrada de um complexo com várias unidades.</p>
    <h2>3. Leitura dos pontos</h2>
    <p>O círculo azul reúne locais próximos. Aproxime o mapa para separá-los. O verde mostra quantos registros compartilham uma coordenada. Abra o ponto para conferir os fundos associados.</p>
    <p>Dois registros no mesmo endereço podem se referir a salas diferentes. A coincidência de coordenadas não comprova propriedade conjunta. A soma das áreas declaradas também pode incluir repetições.</p>
    <p><Link to="/contato">Como informar uma divergência →</Link></p>
  </>
}

function Privacidade(){
  return <>
    <h2>Carteira e favoritos</h2>
    <p>Os valores que você digita em <Link to="/carteira">Minha carteira</Link> ficam no armazenamento local do navegador, junto aos CNPJs escolhidos. Para atualizar as fichas, o site consulta os fundos pelo identificador, sem enviar os valores investidos.</p>
    <p>Os itens em <Link to="/salvos">Salvos</Link> também ficam neste navegador. Outras pessoas que usam o mesmo perfil podem vê-los. Remova cada item na respectiva tela ou limpe os dados de mapafiis.com nas configurações do navegador. A limpeza apaga também a carteira local.</p>
    <h2>Consultas e segurança</h2>
    <p>As buscas e os filtros são enviados à nossa API e podem aparecer no endereço da página e no histórico. Não inclua dados pessoais nos campos de pesquisa.</p>
    <p>A Cloudflare processa informações técnicas, como IP e identificação do navegador, para entregar o site e limitar abusos. O Turnstile verifica a sessão. O cookie de segurança <code>__Host-mf</code> dura até 45 minutos. Bloqueá-lo pode impedir as consultas.</p>
    <h2>Mapas e serviços externos</h2>
    <p>Ao abrir o mapa, seu navegador solicita imagens da região exibida ao OpenStreetMap. Esse serviço recebe o IP e a área solicitada. A Geoapify processa endereços dos informes para localizar os imóveis.</p>
    <p>Consulte as políticas da <a href="https://www.cloudflare.com/privacypolicy/">Cloudflare</a>, da <a href="https://osmfoundation.org/wiki/Privacy_Policy">OpenStreetMap Foundation</a> e da <a href="https://www.geoapify.com/privacy-policy/">Geoapify</a>.</p>
    <h2>Publicidade e consentimento</h2>
    <Preferencias painel/>
    <p>Quando a publicidade estiver habilitada, só carregaremos o Google AdSense após sua autorização. O Google e seus parceiros poderão usar cookies, IP, identificadores do dispositivo e páginas visitadas para personalizar anúncios, medir resultados e prevenir fraudes. Saiba <a href="https://policies.google.com/technologies/partner-sites?hl=pt-BR">como o Google usa esses dados</a>.</p>
    <p>A escolha fica neste navegador até você alterá-la ou apagar os dados do site. Para retirar o consentimento, selecione Recusar nesta página. Isso interrompe novos carregamentos. Para excluir cookies já gravados, use as configurações do navegador.</p>
    <h2>Seus direitos</h2>
    <Canal/>
    <p>Para solicitar informações, acesso, correção ou exclusão de dados pessoais, consulte a página de <Link to="/contato">contato</Link>.</p>
  </>
}

function Termos(){
  return <>
    <h2>Finalidade informativa</h2>
    <p>O Mapa FIIs organiza dados públicos para pesquisa. A presença de um fundo, a ordem dos resultados e as comparações não constituem recomendação de investimento.</p>
    <h2>Confira a referência</h2>
    <p>Os informes podem conter erros, repetições ou informações desatualizadas. Confira o <a href={fonteCvm}>documento original na CVM</a> e os comunicados do fundo antes de tomar decisões. Veja também <Link to="/metodologia">como interpretamos os endereços</Link>.</p>
    <h2>Uso responsável</h2>
    <p>Respeite os limites de consulta e os controles de segurança. Para obter dados em lote, use os arquivos públicos da CVM. Ao reutilizar dados cartográficos, respeite a <a href="https://www.openstreetmap.org/copyright">licença e a atribuição aos colaboradores do OpenStreetMap</a>.</p>
    <p>O serviço pode passar por manutenção e as funcionalidades podem mudar. Guarde uma cópia própria das informações da sua carteira.</p>
  </>
}

function Contato(){
  return <>
    <Canal/>
    <h2>Correções no mapa</h2>
    <p>Informe o código ou CNPJ do fundo, a data de referência e o link da ficha. Descreva a divergência e, se possível, indique a fonte pública para conferência.</p>
    <h2>Privacidade</h2>
    <p>Descreva o pedido e a página envolvida. Não envie documentos, senhas, códigos de acesso ou valores da sua carteira. Consulte a <Link to="/privacidade">política de privacidade</Link>.</p>
  </>
}

const telas={sobre:Sobre,metodologia:Metodo,privacidade:Privacidade,termos:Termos,contato:Contato}

export function Institucional({pagina}:{pagina:Pagina}){
  const Tela=telas[pagina]
  return <div className="pagina" key={pagina}>
    <div className="conteudo infoSite">
      <nav aria-label="Institucional">{rotas.map(r=>
        <NavLink key={r} to={'/'+r}>{paginas[r][0]}</NavLink>)}</nav>
      <article className="bloco"><small>Mapa FIIs</small><h1>{paginas[pagina][1]}</h1><Tela/></article>
    </div>
  </div>
}
