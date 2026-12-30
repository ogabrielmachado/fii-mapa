# Contratos da aplicação web

[Arquitetura](ARCHITECTURE.md) · [Rotas de leitura](../worker/src/v1.ts) · [Validação da sessão](../worker/src/acesso.ts)

A API atende a interface de [mapafiis.com](https://mapafiis.com) na mesma origem. Os caminhos abaixo descrevem o contrato entre o navegador e o Worker. O projeto não oferece uma API aberta para extração em massa.

## Sessões e permissões

O navegador envia a verificação do Turnstile a `POST /api/sessao`. O servidor valida a resposta e emite um cookie assinado com duração de 45 minutos, marcado como `Secure`, `HttpOnly` e `SameSite=Strict`. O Worker confere a sessão, a origem e os metadados da requisição antes de atender a leitura.

O acesso a `/admin` e `/api/admin` exige autorização adicional pelo Cloudflare Access. A rota administrativa `GET /api/admin/status` reúne indicadores de qualidade, cobertura e rotinas. O diagnóstico de saúde da origem permanece privado.

## Consultas de leitura

Todos os caminhos da tabela usam o método GET e o prefixo `/api/v1`.

| Caminho | Resposta e comportamento |
| --- | --- |
| `/fundos` | Até 40 correspondências. O parâmetro `q` aceita nome, código ou CNPJ. |
| `/fundos/:id` | Ficha do fundo por código ou CNPJ. Com `incluir=carteira`, reúne carteira e histórico da mesma carga. |
| `/fundos/:id/historico` | Série em ordem de referência, com revisão, quantidade de registros e cobertura da área. |
| `/fundos/:id/imoveis` | Participações declaradas pelo fundo. |
| `/tipos` | Tipos de imóvel distintos na versão ativa. |
| `/imoveis` | Página de até 30 registros em `itens`. O campo `mais` indica se existe outra página. |
| `/imoveis/:id` | Detalhes do registro, origem, qualidade e localização disponível. |
| `/pontos` | Identificação da carga, total de participações e coordenadas com a quantidade de registros por ponto. |

As consultas de lista e mapa compartilham `q`, `ticker`, `tipo` e `bbox`. O recorte usa **oeste, sul, leste, norte**, em graus decimais. A lista também aceita `pagina`, `localizados=1` e, para leituras espaciais, `carga`. A interface mantém os filtros ao consultar os detalhes de um agrupamento.

O Worker só consulta o cache interno após autorizar a sessão. As listas de tipos e fundos sem parâmetros podem reutilizar respostas por até 60 segundos. A consulta de pontos e as leituras do mapa vinculadas à carga evitam reutilizar respostas desatualizadas.

## Respostas que exigem ação da interface

| HTTP | Tratamento |
| --- | --- |
| 400 | Corrigir o identificador, os filtros ou o recorte. |
| 401 | Renovar a sessão. Consultas simultâneas compartilham a verificação. |
| 403 | Respeitar a recusa de acesso. |
| 404 | Informar que a ficha ou o recurso não foi encontrado. |
| 409 | Em caso de ticker ambíguo, consultar pelo CNPJ. Se a versão mudou, atualizar o mapa. |
| 422 | Reduzir a área ou refinar os filtros quando o recorte passar de 900 pontos. |
| 429 | Aguardar antes de tentar novamente. |
| 503 | Informar indisponibilidade temporária. A ausência de resposta não significa uma carteira vazia. |
