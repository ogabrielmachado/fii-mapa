<img src="frontend/public/favicon.svg" alt="" width="72" height="72">

# Mapa FIIs

[**Explorar o mapa**](https://mapafiis.com/) · [Buscar fundos](https://mapafiis.com/fundos) · [Comparar carteiras](https://mapafiis.com/comparar) · [Metodologia](https://mapafiis.com/metodologia)

O Mapa FIIs mostra onde ficam os imóveis que os fundos de investimento imobiliário brasileiros declaram à CVM. O portal combina a consulta por região com as carteiras e as séries trimestrais dos fundos. Cada ficha permite voltar ao contexto do informe que deu origem ao registro.

## O que dá para descobrir

| Pergunta | Onde procurar |
| --- | --- |
| Quais fundos declararam imóveis nesta região? | No **mapa**, delimite a área, filtre por tipo ou fundo e abra um ponto para ver os registros associados. |
| Que imóveis compõem a carteira de um fundo? | Em **Fundos**, pesquise por nome, ticker ou CNPJ. A ficha mostra o histórico, as áreas declaradas e os imóveis com e sem localização. |
| Como duas carteiras diferem? | Em **Comparar**, selecione até três fundos para confrontar segmentos, tipos de imóvel, áreas e cobertura do mapa. |
| Como acompanhar minha seleção? | Em [Minha carteira](https://mapafiis.com/carteira), registre os valores investidos. Em [Salvos](https://mapafiis.com/salvos), guarde fundos e imóveis. As duas seleções ficam no navegador. |

### Como ler um ponto no mapa

Imagine que um fundo declarou duas salas no mesmo prédio e um terceiro imóvel cujo endereço ainda precisa de revisão. A carteira contém três registros. O mapa pode mostrar um único ponto, com duas participações localizadas. O terceiro registro continua disponível na ficha do fundo.

Por isso, o portal separa **registros declarados**, **registros com coordenadas** e **pontos distintos**. Um endereço compartilhado por dois fundos, por si só, não comprova copropriedade. A cobertura varia conforme a qualidade dos endereços informados.

## Como o portal é construído

```mermaid
flowchart LR
    CVM["Informes da CVM"] --> ETL["Python · validação e histórico"]
    ETL --> PG[("PostgreSQL + PostGIS")]
    PG <--> GEO["Python · fila de endereços"]
    GEO <--> G["Geoapify"]
    PG <--> API["Origem privada na Oracle Cloud"]
    API <--> W["Cloudflare Worker · Hono"]
    W --> APP["Portal · React e Leaflet"]
    W --> ADM["Painel protegido pelo Access"]
```

**Uma versão consistente dos dados.** O importador identifica os arquivos de origem, escolhe as revisões dos informes e confere os totais. Uma transação publica a nova versão depois das validações. Se a carga falhar, as consultas continuam usando a versão anterior.

**Consultas espaciais sob demanda.** O PostGIS seleciona os registros da área visível. O navegador recebe coordenadas e contagens e busca os detalhes quando o usuário abre um agrupamento. A lista de imóveis continua útil mesmo quando o mapa de fundo está indisponível.

**Localização com revisão humana.** O processamento agrupa endereços equivalentes antes de consultar a Geoapify. A equipe pode conferir as linhas afetadas por uma correção, registrar o motivo e restaurar o resultado automático. O endereço original da CVM é preservado.

**Acesso e privacidade.** O Worker entrega a interface e a API na mesma origem. O Turnstile participa da validação das sessões de consulta. O painel administrativo exige autorização separada pelo Cloudflare Access. Os valores da carteira pessoal ficam no dispositivo. Consulte a [política de privacidade](https://mapafiis.com/privacidade).

## Documentação técnica

| Tema | Conteúdo |
| --- | --- |
| [Arquitetura](docs/ARCHITECTURE.md) | Componentes, fronteiras de acesso e fluxo das consultas |
| [Ingestão dos informes](docs/DATA_PIPELINE.md) | Fontes, retificações, construção da série e publicação |
| [Modelo de dados](docs/DATABASE.md) | Identidade dos registros, geometrias e indicadores |
| [Geocodificação](docs/GEOCODING.md) | Critérios de aceitação, cotas e revisão das coordenadas |
| [Interface web](frontend/README.md) e [API](docs/API.md) | Navegação, carregamento do mapa e contratos de leitura |
| [PostgreSQL e PostGIS](postgres/README.md) | Esquema, serviços e restauração isolada |
| [Operação](docs/OPERATIONS.md) | Validação, publicação, rotinas e recuperação |

## Fontes e limites de interpretação

Os dados vêm dos [informes trimestrais de FIIs da CVM](https://dados.cvm.gov.br/dataset/fii-doc-inf_trimestral). A base inclui fundos sem negociação em bolsa. A presença de um ticker não confirma negociação atual. Uma variação entre informes pode refletir uma retificação ou mudança de descrição. Para decisões de investimento, consulte os documentos oficiais do fundo.

O projeto usa [Geoapify](https://www.geoapify.com/) e dados cartográficos de [© colaboradores do OpenStreetMap](https://www.openstreetmap.org/copyright). O código segue a licença MIT. Os dados e serviços de terceiros mantêm suas próprias licenças e condições de uso.

[Sobre o projeto](https://mapafiis.com/sobre) · [Termos de uso](https://mapafiis.com/termos) · [Contato e correções](https://mapafiis.com/contato)
