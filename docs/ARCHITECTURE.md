# Arquitetura do Mapa FIIs

[Visão do portal](../README.md) · [API](API.md) · [Operação](OPERATIONS.md)

A V2 separa a publicação dos informes da consulta interativa. O processamento de arquivos e as operações espaciais acontecem na Oracle Cloud. A Cloudflare atende o navegador, valida a sessão e encaminha as consultas permitidas. Assim, explorar uma região não exige abrir os arquivos da CVM nem chamar um serviço de geocodificação.

## Caminho de uma consulta

1. O [Worker em Hono](../worker/src/staging.ts) serve o HTML e os arquivos compilados pelo Vite no domínio do portal. O roteador React escolhe a vista a partir do endereço da página.
2. O [controle de acesso](../worker/src/acesso.ts) valida a sessão e aplica limites. A [camada de rotas](../worker/src/v1.ts) interpreta os filtros e rejeita combinações inválidas.
3. A conexão privada com a OCI passa pelo Cloudflare Tunnel e pelo serviço vinculado ao Worker. O vínculo chamado `OCI_HISTORICO` atende também catálogo, mapas e indicadores.
4. O [serviço Python](../postgres/leitura.py) executa consultas parametrizadas sobre a versão ativa. O PostgreSQL reúne os informes e as participações. O PostGIS aplica os recortes espaciais.
5. A interface combina a resposta com a navegação local. Os mosaicos do OpenStreetMap formam o fundo do mapa e são carregados separadamente dos pontos.

## Por que lista e mapa seguem caminhos diferentes

A lista deve incluir registros sem coordenadas. O mapa precisa de posições válidas e pode reunir muitas linhas em um único marcador. Por isso, a lista usa páginas de até 30 registros e o mapa usa uma [consulta agregada](../postgres/pontos_compactos.sql). Apenas a abertura do agrupamento exige recuperar as linhas correspondentes.

A interface primeiro reúne os registros com coordenadas iguais. A cada nível de zoom, o [agrupamento visual](../frontend/src/agrupar.ts) usa uma grade de 46 pixels para comparar cada local apenas com as âncoras da mesma célula e das oito vizinhas. O primeiro ponto a menos de 46 pixels define a âncora do grupo. Esse agrupamento preserva a posição de um dos locais e não altera os endereços no banco.

O identificador de carga permite detectar uma troca de versão entre as duas consultas. Como uma correção geográfica pode ocorrer sem nova publicação da CVM, a interface também confere a distribuição dos registros pelos pontos. Uma divergência pede atualização do recorte.

## Administração e isolamento

O Cloudflare Access protege o painel e as rotas administrativas. O Worker confere a identidade antes de servir o painel ou aceitar uma revisão. A [revisão de endereços](../worker/src/review.ts) mostra o conjunto afetado e exige confirmação. A origem verifica a assinatura do pedido antes de gravar a decisão. O painel envia a diretiva `no-store` para evitar o armazenamento das respostas administrativas. O navegador descarta a visualização ao sair e verifica a sessão ao restaurar a página pelo histórico.

O banco guarda os dados declarados, as versões e as revisões. A carteira pessoal e os favoritos permanecem no navegador. A consulta de um fundo pode transmitir seu identificador à API sem enviar o valor investido.

## Limites entre versões

A V2 usa [PostgreSQL e PostGIS](../postgres/README.md) como origem das consultas. A API usa a conexão privada com a OCI. Se a origem ficar indisponível, o portal informa a falha e permite tentar novamente. O nome técnico `staging` identifica o Worker que atende o domínio oficial.
