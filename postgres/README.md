# Persistência e consultas espaciais

[Arquitetura](../docs/ARCHITECTURE.md) · [Modelo de dados](../docs/DATABASE.md) · [Operação](../docs/OPERATIONS.md)

Este diretório concentra a camada PostgreSQL e PostGIS da V2 na Oracle Cloud. O serviço de leitura e os processos de dados usam conexões locais com o banco. O Worker chega ao serviço de aplicação pelo túnel privado.

## Como navegar pelo código

| Componente | Responsabilidade |
| --- | --- |
| [Esquema](schema.sql) e [papel de importação](etl_role.sql) | Estrutura das cargas, relações, índices e permissões de publicação |
| [Origem HTTP](leitura.py) e [permissões de leitura](leitura.sql) | Consultas parametrizadas e separação entre leitura e escrita autorizada |
| [Carteira](carteira.sql) e [indicadores](indicadores.sql) | Permissões de leitura e qualidade das informações declaradas |
| [Pontos compactos](pontos_compactos.sql) e [mapa](mapa.sql) | Contagem por coordenada e consulta dos registros na área |
| [Geocodificação](geo.sql) e [reservas](cota_1500.sql) | Controle de privilégios e cota compartilhada |
| [Revisões](administracao.sql) e [validação](../worker/src/review.ts) | Verificação e persistência das decisões administrativas |
| [Backup](backup.py) e [ensaio externo](ensaio_externo.py) | Cópia verificada e restauração independente |

## Concorrência e consistência

A publicação troca a versão ativa ao término da transação. A geocodificação usa um bloqueio de sessão para evitar lotes concorrentes e confirma a reserva antes da consulta externa. A escrita de resultados verifica se a carga continua ativa e se uma revisão manual passou a proteger a chave.

O recorte espacial usa a ordem longitude e latitude. Os índices de geometria atendem à interseção com o retângulo visível. A representação de geografia permite calcular distâncias em metros. As correções manuais têm precedência na visão de pontos ativos.

## Recuperação

O [ensaio local](ensaio.sh) verifica a restauração antes do envio ao armazenamento de objetos. O [ensaio externo](ensaio_externo.py) baixa a cópia do dia UTC e abre um cluster temporário sem rede TCP. Ele confere versão, totais, distribuição por coordenada, reservas e reversão de uma transação de teste. Uma execução bem-sucedida não substitui a conferência da data da cópia.

Os instaladores de atualização são específicos para versões de origem e conferem arquivos antes da troca. Não encadeie todos os scripts do diretório. Consulte o [procedimento de operação](../docs/OPERATIONS.md) para identificar a rotina aplicável.
