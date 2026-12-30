# Dos informes da CVM à carteira publicada

[Arquitetura](ARCHITECTURE.md) · [Modelo de dados](DATABASE.md)

A CVM divulga [informes trimestrais de FIIs](https://dados.cvm.gov.br/dataset/fii-doc-inf_trimestral) em arquivos anuais. O processamento distingue três datas que respondem a perguntas diferentes.

| Data | Significado |
| --- | --- |
| Referência do informe | Período a que os dados se referem |
| Publicação da carga | Quando o portal passou a servir a versão validada |
| Revisão da localização | Quando uma coordenada foi conferida ou corrigida |

## Formação da carteira

O [importador PostgreSQL](../etl/snapshot_pg.py) usa os dois arquivos anuais mais recentes para compor a carteira corrente. O processamento seleciona a maior revisão de cada informe por CNPJ e referência. Para cada fundo, a carteira reflete a referência mais recente encontrada nessa janela.

Para associar um ticker, a [transformação dos arquivos](../etl/snapshot.py) cruza o CNPJ do emissor, o prefixo do ISIN e a indicação de negociação em bolsa. Um código só aparece quando há um candidato único e ele não se repete em outro fundo. O CNPJ permite identificar o fundo mesmo nesses casos.

A [coleta semanal](../postgres/mapafiis-cvm.service) solicita arquivos desde 2016. Os anos adicionais estendem a série dos fundos presentes na janela corrente. A coleção resultante não equivale a um cadastro de todos os fundos que já existiram. Um trimestre com informe e nenhuma linha imobiliária é diferente de um trimestre sem informe.

## Publicação consistente

1. O importador calcula o SHA-256 de cada arquivo e combina o manifesto com a versão do formato. Uma carga idêntica já publicada não é reinserida.
2. Um bloqueio transacional serializa as publicações. O importador verifica a continuidade dos anos, a preservação das fontes anteriores e quedas superiores a 10% nas contagens de fundos, registros ou referências históricas.
3. A carga usa `COPY` para inserir as tabelas. Cada informe precisa coincidir com a revisão e a contagem da série histórica na mesma referência.
4. A troca de `versao_ativa` ocorre na mesma transação. Uma falha desfaz a publicação inteira.

A [geocodificação](GEOCODING.md) ocorre separadamente. Um registro pode entrar na carteira antes de receber uma coordenada. Alterações de quantidade, descrição ou área entre trimestres exigem consulta aos documentos originais antes de atribuir uma compra ou venda ao fundo.
