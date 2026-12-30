// Entrada independente da aplicação pública, sem imports dinâmicos.
import {build} from 'vite'

await build({
  configFile:false,
  publicDir:false,
  mode:'staging',
  build:{
    outDir:'dist-staging/assets',
    emptyOutDir:false,
    lib:{entry:'src/mapaRevisao.ts',name:'MapaRevisao',formats:['iife'],fileName:()=> 'revisao-v1.js',cssFileName:'revisao-v1'}
  }
})

// A recuperação precisa estar disponível antes do primeiro módulo externo.
const {readFileSync,writeFileSync}=await import('node:fs')
const pagina='dist-staging/index.html'
const html=readFileSync(pagina,'utf8')
const recuperar=readFileSync('recuperar-staging.js','utf8')
if(!html.includes('</title>'))throw Error('Cabeçalho da homologação ausente')
writeFileSync(pagina,html.replace('</title>',()=>'</title><meta name="robots" content="noindex, nofollow">\n    <script>'+recuperar+'</script>'))
