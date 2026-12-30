// Executado após o build limpo. Só conserva módulos públicos com hash do Vite.
import {mkdirSync,readFileSync,readdirSync,writeFileSync,renameSync,existsSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'

const pasta=fileURLToPath(new URL('../frontend/dist-staging/assets/',import.meta.url))
const cache=fileURLToPath(new URL('./.wrangler/',import.meta.url))
const publicado=join(cache,'ativos-publicados.json')
const candidato=join(cache,'ativos-candidatos.json')
const permitido=/^(?:index|jsx-runtime|Explorar|Catalogo|Mapa|GraficoInformes)-[\w-]{8}\.(?:js|css)$/
const acao=process.argv[2]
if(acao==='confirmar'){
  renameSync(candidato,publicado)
}else if(acao==='preparar'){
  mkdirSync(cache,{recursive:true})
  const atuais=readdirSync(pasta).filter(nome=>permitido.test(nome))
  if(!atuais.some(nome=>nome.startsWith('index-')&&nome.endsWith('.js')))throw Error('Build ausente')
  const arquivos=Object.fromEntries(atuais.map(nome=>[nome,readFileSync(join(pasta,nome),'base64')]))
  writeFileSync(candidato,JSON.stringify(arquivos))
  if(existsSync(publicado)){
    const anteriores=JSON.parse(readFileSync(publicado,'utf8'))
    for(const [nome,conteudo] of Object.entries(anteriores)){
      if(permitido.test(nome)&&!Object.hasOwn(arquivos,nome))
        writeFileSync(join(pasta,nome),Buffer.from(conteudo,'base64'),{flag:'wx'})
    }
  }
}else throw Error('Ação inválida')
