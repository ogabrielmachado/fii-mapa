# Como um endereço chega ao mapa

[Modelo de dados](DATABASE.md) · [Operação](OPERATIONS.md)

Os informes podem descrever lojas, salas, parcelas ou edifícios inteiros em texto livre. O portal mantém o texto recebido e trabalha com uma representação separada para localizar o endereço. Isso permite rever uma coordenada sem alterar a declaração do fundo.

## Da triagem à coordenada

1. O [analisador](../etl/enderecos.py) separa os componentes disponíveis. A fila prioriza endereços com logradouro, número, município e UF reconhecíveis. Uma sugestão de município ainda precisa de conferência.
2. O [planejador](../etl/geo.py) reúne consultas equivalentes e ordena os grupos pela quantidade de participações que podem se beneficiar. Uma consulta pode cobrir várias linhas.
3. O [geocodificador](../etl/main.py) solicita resultados no Brasil e considera edificações ou estabelecimentos de origem OpenStreetMap, com confiança mínima de 0,8. O código confere limites geográficos e componentes do endereço antes de aceitar a posição.
4. O [processador PostgreSQL](../etl/geo_pg.py) verifica a versão ativa e preserva coordenadas manuais. A consulta aceita indica uma localização provável. Ainda pode haver unidades distintas no mesmo ponto.

## O que acontece quando faltam dados

| Situação | Comportamento |
| --- | --- |
| Endereço sem informação suficiente | Continua disponível na carteira. Pode exigir tratamento do cadastro. |
| Sem confirmação | Os candidatos não cumpriram os critérios. A chave permanece para revisão, sem repetição automática diária da mesma consulta. |
| Falha técnica | Interrompe a rodada. A chave pode voltar à fila após um dia, até três tentativas. |
| Coordenada confirmada, bloqueada ou revisada manualmente | A fila automática preserva a decisão. |
| Fila elegível vazia | O processamento termina sem consumir consultas. Uma nova carga pode trazer candidatos. |

## Revisão humana

No painel, a equipe pode buscar por endereço, imóvel ou ticker e examinar todas as participações da chave. Se a chave reunir locais distintos, é preciso resolver a ambiguidade antes de confirmar uma posição comum.

Para conferir uma posição, abra o mapa de revisão e aproxime até o nível 16 ou superior. Confira o logradouro, o número e o município em uma fonte autorizada. Os limites numéricos do mapa só validam a faixa das coordenadas. Registre a justificativa sem incluir dados pessoais.

A revisão registra coordenadas, autor, motivo e instante. O controle de versão impede gravar sobre uma revisão mais recente. A ação **Voltar ao dado automático** registra uma nova decisão. Se não houver resultado automático, o imóvel volta a ficar sem posição.

## Cota e frequência

O [controle de reservas](../postgres/cota_1500.sql) limita o projeto a 1.500 consultas por dia UTC, compartilhadas entre disparos manuais e automáticos. Cada tentativa reserva uma unidade antes da chamada externa. Uma interrupção pode consumir uma reserva. Os demais usos da chave ficam fora do contador do portal.

A [rotina diária](../postgres/agenda_geo.py) prevê até 15 lotes de 100 e verifica a fila a cada lote. Uma recusa por franquia interrompe a execução. O [guia de operação](OPERATIONS.md) explica como distinguir a configuração prevista da agenda ativa na VM.

A geocodificação utiliza [Geoapify](https://www.geoapify.com/geocoding-api/) e [© colaboradores do OpenStreetMap](https://www.openstreetmap.org/copyright). O navegador solicita separadamente os mosaicos do mapa de fundo.
