# Operação do Mapa FIIs

[Arquitetura](ARCHITECTURE.md) · [Banco de dados](../postgres/README.md) · [API](API.md)

O domínio [mapafiis.com](https://mapafiis.com/) recebe a aplicação V2. O script de entrega aponta para `fii-mapa-v2-prod` e **uma publicação nesse destino afeta o domínio**. Use o script de entrega para preparar os ativos e validar os vínculos. Confirme o destino antes de qualquer mudança.

O nome de exibição da VM na Oracle é `mapafiis-v2-prod-postgis`. O [ajuste do nome local](../postgres/nome_producao.sh) é uma migração única para a máquina anterior. Execute como root fora das rotinas agendadas. O script guarda cópias dos arquivos antes de alterar o hostname, as condições do systemd e as verificações dos programas instalados. Após a migração, confira o nome novamente depois de uma reinicialização, pois a rede pode fornecer o nome via DHCP. O destino físico dos backups permanece independente do nome da VM.

## Rotinas e sinais de saúde

| Rotina | Calendário definido no código | Evidência de execução |
| --- | --- | --- |
| [Coleta da CVM](../postgres/mapafiis-cvm.timer) | Segunda-feira às 07h00 de Brasília | Resultado do serviço, instante de conclusão e versão ativa |
| [Backup](../postgres/backup-diario.conf) | Diariamente às 05h de Brasília | Resultado do serviço, data do objeto e restauração independente |
| [Geoapify](../postgres/mapafiis-diario.timer) | Diariamente às 05h30 de Brasília | Resultado do serviço, reservas e cobertura do mapa |

A frequência da coleta indica quando o portal procura arquivos. A referência de cada informe continua sendo trimestral. Uma coleta sem alterações pode terminar com sucesso sem mudar a versão publicada.

Os dois horários diários dependem da instalação de [instalar_agenda.sh](../postgres/instalar_agenda.sh) na VM de produção. O instalador requer privilégios administrativos, verifica a versão da origem e a cota, preserva uma cópia anterior e tenta reverter a atualização se a validação falhar. Execute a partir do pacote íntegro da versão, mantendo os arquivos de postgres juntos. A instalação valida os hashes locais sem baixar versões antigas do GitHub. A confirmação final é `FII_agenda_ok`.

Confira a agenda efetiva na VM com `TZ=America/Sao_Paulo systemctl list-timers mapafiis-backup.timer mapafiis-diario.timer mapafiis-cvm.timer`. A persistência dos timers permite recuperar uma execução perdida após reiniciar. Se faltar uma previsão, verifique se a unidade existe e está ativa. Um serviço inativo entre execuções pode ter concluído normalmente.

O painel informa o término da última execução e o próximo horário conhecido em Brasília. **OK** indica conclusão, inclusive se a fila estiver vazia. **Pendente** indica uma previsão futura. **Falha** pede investigação antes de repetir o processamento. Uma data ausente não comprova execução.

Para suspender novas rodadas automáticas de geocodificação, o administrador da VM pode usar `systemctl disable --now mapafiis-diario.timer`. O lote em andamento continua. Confira as [regras da fila](GEOCODING.md) antes de um disparo manual. O teto diário é compartilhado e a rotina evita iniciar consultas enquanto os dias UTC e de Brasília divergem.

## Diagnóstico e recuperação

No ambiente de operação com SDK da OCI e acesso autorizado, use os comandos abaixo a partir da raiz do projeto. Mantenha as credenciais fora do repositório e das saídas compartilhadas.

| Verificação | Comando |
| --- | --- |
| Serviços, carga e contagens | `python scripts/diagnostico_oci.py` |
| Regras HTTPS de produção, sem usar uma sessão pessoal | `python scripts/diagnostico_oci.py --dominio` |
| Restauração isolada do objeto do dia UTC | `python scripts/diagnostico_oci.py --backup` |
| Restauração com conferência de uma data de reservas | `python scripts/diagnostico_oci.py --backup --reservas AAAA-MM-DD TOTAL` |

Substitua a data e o total pelo dia UTC encerrado e pelo número de reservas do projeto nesse dia. A opção aceita de 1 a 1.500 reservas. Sem essa opção, o ensaio também compara as reservas do dia corrente com a API.

O [backup externo](../postgres/backup.py) reaproveita sete nomes de objetos em rotação. Confira a última modificação do objeto. Para aceitar a restauração, exija `FII_ensaio_ok` e código zero. O ensaio compara o arquivo com a API ativa. Se a geocodificação ou a coleta rodou depois da cópia, uma diferença pode refletir dados mais novos. Compare os horários antes de concluir que o arquivo está corrompido. Uma restauração sobre o banco ativo é uma operação separada.

## Administração e segurança

- Mantenha o banco e a origem de leitura fora da internet pública. O túnel privado atende o Worker. O Access protege o painel e a API administrativa.
- Verifique o domínio principal, o redirecionamento de www, o certificado TLS e a proteção dos endereços alternativos. Os vínculos de domínio são administrados fora do Wrangler.
- Monitore recusas de sessão, limites de frequência e erros de origem. O Worker registra eventos amostrados. Nunca registre cookies, tokens, chaves ou endereços autenticados.
- Antes de sair, salve as edições. Com o painel e a revisão em duas abas, use **Sair**. A outra aba deve descartar os dados. Teste também **Voltar** depois de concluir a saída pelo Access. Se o navegador bloquear a comunicação entre abas e o armazenamento, feche as abas restantes.
- Para [revisar endereços](GEOCODING.md), confira todas as linhas da chave e registre o motivo sem dados pessoais. A revisão permanece restrita ao painel.

### Diagnóstico de incidentes

| Sinal | Primeira verificação |
| --- | --- |
| A página abre, mas as consultas retornam 503 | Confira o túnel, a API de origem e o PostgreSQL. Verifique a saúde local antes de alterar a camada de proteção. |
| Consultas legítimas recebem 403 | Compare os eventos do WAF com a validação de sessão e o domínio do Turnstile. Preserve a política do Access durante o diagnóstico. |
| O painel pede login repetidamente | Confira emissor, audiência e identidade permitida na configuração do Access e no [validador do painel](../worker/src/admin.ts). |
| A versão restaurada diverge da atual | Compare o instante do objeto com a troca de carga e com a última rodada geográfica. |
| Uma aba aberta antes da publicação deixa de carregar | Confira o arquivo indicado no HTML e o tipo de conteúdo devolvido. Um módulo JavaScript ausente pode receber o HTML de entrada. |

### Monitoramento externo

O [verificador de domínio](../scripts/conferir_dominio.py) pode ser executado por um monitor externo com Python 3 e acesso HTTPS. Use `python scripts/conferir_dominio.py` na homologação e acrescente `--lancamento` após a abertura. O processo retorna zero quando todas as verificações passam. Em caso de falha, encaminhe as linhas `FII_falha` à equipe responsável pelo portal. O script não agenda execuções nem envia notificações.

O teste confere o HTML, o módulo de entrada, os redirecionamentos e as restrições de acesso sem credenciais. No lançamento, verifica também o sitemap, as URLs canônicas, os metadados Open Graph, a imagem PNG de 512 pixels e os dados estruturados em JSON-LD. Uma resposta 403 esperada na API confirma o bloqueio da consulta anônima. Para avaliar a saúde da origem e a atualização dos dados, consulte o painel autenticado.

## Validação e entrega

A rotina de validação usa Node 24, o ambiente Python do ETL, Psycopg 3 e dependências instaladas em `frontend`, `worker` e `tests`. O [script de validação](../scripts/validar_v2.sh) interrompe na primeira falha.

- `sh scripts/validar_v2.sh` verifica o processamento, a origem, o Worker, os builds padrão e de homologação da V2 e a simulação de publicação.
- `sh scripts/validar_v2.sh --navegador` acrescenta testes em Chromium com Playwright. Inclui cobertura, páginas institucionais, mapa móvel, rede lenta, consentimento e saída. Os serviços externos são simulados.
- `python tests/painel.py` e `python tests/mapa_revisao.py` verificam o painel e a conferência de endereços com dados fictícios. Valide separadamente o celular físico, o Turnstile e uma sessão real do Access.

O Worker gera as declarações de tipos antes dos testes e do empacotamento. Para executar apenas o TypeScript em uma cópia nova, rode `npm run cf-typegen` em `worker` antes de `npx tsc --noEmit`. O comando `npm run deploy` executa somente uma simulação. Os ensaios remotos de pontos e cota conferem os arquivos da branch principal contra os hashes da cópia local. Use a versão já integrada para esses ensaios.

Para uma entrega autorizada, confira a branch, os workflows e o [destino do Worker](../worker/wrangler.staging.json). Execute `sh worker/staging.sh --dry-run` e confirme o Worker da V2, a entrada `src/staging.ts` e o vínculo privado. Somente então use `sh worker/staging.sh`. Confira o domínio e a navegação após a entrega. Se uma página antiga falhar ao abrir, confira o tipo de conteúdo dos módulos solicitados e a retenção dos arquivos da versão anterior.

## Indexação e monetização

Por padrão, o Worker mantém `noindex` no HTML e no cabeçalho HTTP, usa o [robots.txt da homologação](../frontend/robots.staging.txt) e responde 404 em `/sitemap.xml`. A [prévia local](../scripts/sitemap_v2.py) permite conferir as oito URLs antes da abertura.

No modo de lançamento, o [Worker](../worker/src/seo.ts) entrega título, descrição e URL canônica no primeiro HTML de cada página pública de https://mapafiis.com. O [catálogo de metadados](../frontend/src/metadados.ts) também alimenta a navegação React. O sitemap inclui mapa, fundos, comparação e cinco páginas institucionais. Consultas com parâmetros, carteira, salvos e fichas individuais continuam fora da indexação. A API e o painel mantêm seus controles de acesso independentemente das regras de rastreamento.

1. Simule com `sh worker/staging.sh --lancamento --dry-run`. Confira o destino da V2 e registre a versão ativa do Worker e o commit atual da main para eventual reversão.
2. Valide as rotinas na Oracle e obtenha autorização para integrar a branch e publicar. Confira se o commit aprovado corresponde ao código testado. Use `sh worker/staging.sh --lancamento` na entrega e nas atualizações que devam manter a indexação.
3. Execute `python scripts/conferir_dominio.py --lancamento` de uma rede externa. Confira também a navegação real, o desafio do Turnstile e o acesso administrativo. Depois de validar, envie `https://mapafiis.com/sitemap.xml` ao Search Console.
4. Se precisar reverter a entrega, restaure a versão anterior do Worker no histórico de implantações da Cloudflare. Para suspender apenas a indexação, publique o mesmo código pelo procedimento de homologação sem `--lancamento`. Valide com `python scripts/conferir_dominio.py` quando retornar à homologação. A retirada de resultados já indexados pode exigir ação no Search Console.

A ativação de publicidade tem configuração própria. Verifique a entrega do e-mail de contato e os procedimentos de privacidade antes da abertura pública.
