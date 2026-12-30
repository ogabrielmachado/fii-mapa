# Interface do Mapa FIIs

[Portal](https://mapafiis.com/) · [Arquitetura](../docs/ARCHITECTURE.md) · [Contratos da API](../docs/API.md)

A interface usa React, TypeScript, React Router e Leaflet. A pergunta do usuário determina a entrada na pesquisa. Quem conhece a região pode abrir o mapa. Quem conhece o fundo pode começar pelo catálogo. As duas jornadas levam à mesma ficha de imóvel.

| Experiência | Implementação |
| --- | --- |
| Exploração por endereço, tipo e fundo | [Explorar](src/Explorar.tsx), [Mapa](src/Mapa.tsx) e [agrupamentos](src/MesmoPonto.tsx) |
| Busca por nome, código, CNPJ e segmento | [Catálogo](src/Catalogo.tsx) |
| Carteira declarada, imóveis e histórico | [Fichas](src/Perfis.tsx) e [gráfico de informes](src/GraficoInformes.tsx) |
| Comparação de até três fundos | [Comparar](src/Comparar.tsx) |
| Valores investidos e itens salvos | [Minha carteira](src/MinhaCarteira.tsx) e [Favoritos](src/Favoritos.tsx) |
| Metodologia, termos, privacidade e contato | [Páginas institucionais](src/Institucional.tsx) |

## Navegação e carregamento

Na ficha do fundo, o filtro de localização combina-se com a busca textual. O endereço da página conserva a seleção ao voltar dos detalhes. Os links canônicos omitem filtros e termos de busca. Carteira e favoritos são pessoais e ficam no armazenamento local do navegador. Limpar os dados do site pode apagá-los.

No celular, a lista abre antes do mapa. O [mapa sob demanda](src/MapaSobDemanda.tsx) adia o carregamento do componente. Se os mosaicos demorarem mais de oito segundos, o usuário pode recarregar o fundo e manter os marcadores.

A [entrada da aplicação](src/main.tsx) abre a V2 em todos os modos. As consultas passam por `/api` no próprio domínio. O painel administrativo é renderizado pelo [Worker](../worker/src/admin.ts) e inclui um [mapa próprio para revisão](src/mapaRevisao.ts). Os [testes de navegador](../docs/OPERATIONS.md) cobrem os principais fluxos.
