# Modelo de dados e interpretação dos indicadores

[Esquema PostgreSQL](../postgres/schema.sql) · [Ingestão](DATA_PIPELINE.md) · [Geocodificação](GEOCODING.md)

O modelo distingue o documento de origem, a linha declarada e o local no mapa. A consulta de carteira parte do CNPJ. A agregação espacial parte das coordenadas.

| Relação | Unidade representada |
| --- | --- |
| `cargas` e `versao_ativa` | Manifesto, resumo e seleção da versão publicada |
| `informes` | Informe mais recente por carga e CNPJ |
| `participacoes` | Uma linha da carteira, com campos da fonte, identificação e indicadores de qualidade |
| `historico_v2` | Totais por carga, CNPJ e referência trimestral |
| `geocodificacoes` | Resultado automático, precisão, tentativas e bloqueio por chave |
| `revisoes_geo` | Eventos de revisão manual com motivo, autoria e instante |
| `pontos_manuais` e `pontos_ativos` | Visões que resolvem a precedência da revisão sobre a localização automática |
| `geo_cota` | Reservas diárias por data UTC, definidas no [controle de geocodificação](../postgres/geo.sql) |

## Identidade e localização

A [identificação de uma participação](../etl/snapshot.py) combina CNPJ, nome do imóvel, endereço normalizado e número da ocorrência na ordem de origem. O sistema usa os primeiros 24 caracteres hexadecimais do hash SHA-256 dessa combinação. Uma retificação pode mudar essa identificação. A chave geográfica permite compartilhar uma coordenada entre linhas e fundos. Não é uma matrícula imobiliária.

O PostGIS representa cada ponto em WGS84, SRID 4326. A construção da geometria usa longitude antes de latitude. Índices GiST apoiam consultas de geometria e geografia. A contagem de pontos agrupa coordenadas coincidentes, mesmo que venham de chaves distintas.

## Como interpretar os totais

- **Cobertura do mapa** divide o número de registros localizados pelo total de registros da seleção. Contar marcadores no numerador subestimaria a cobertura de prédios com várias unidades.
- **Área declarada** soma os valores conhecidos. Se nenhuma área estiver disponível, a soma fica nula. A quantidade de linhas com área permite avaliar se o total é parcial. Áreas menores ou iguais a zero ou a partir de 10 milhões de m² recebem um alerta de revisão. Esse limite é uma heurística de qualidade.
- **Repetições e endereços compartilhados** sinalizam situações para conferência. Os alertas podem se sobrepor e não autorizam excluir linhas automaticamente.
- **Histórico** representa o que foi declarado em cada período. A interface preserva lacunas e distingue ausência de documento de um informe com zero imóveis.
