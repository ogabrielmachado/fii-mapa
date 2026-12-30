#!/bin/sh
set -eu
cd "$(dirname "$0")"
case "$*" in
  ""|--dry-run) ;;
  "--lancamento --dry-run") set -- --dry-run --define INDEXAR_PORTAL:true ;;
  --lancamento) set -- --define INDEXAR_PORTAL:true ;;
  *) echo "Opção inválida"; exit 2 ;;
esac
node -e 'const c=require("./wrangler.staging.json"), v=c.vpc_services;
if(c.name!=="fii-mapa-v2-staging" || c.main!=="src/staging.ts" || c.routes || c.route ||
 c.d1_databases || c.env || v?.length!==1 || v[0].binding!=="OCI_HISTORICO" ||
 v[0].service_id!=="01a2b12c-8463-7931-9ef0-fa7002b05c78") process.exit(1)'
(cd ../frontend && npx tsc -b && npx vite build --mode staging --outDir dist-staging && node build-revisao.mjs && cp robots.staging.txt dist-staging/robots.txt)
npm run cf-typegen
npx tsc --noEmit
node ativos-staging.mjs preparar
npx wrangler deploy --config wrangler.staging.json "$@"
if [ "${1:-}" != --dry-run ]; then node ativos-staging.mjs confirmar; fi
