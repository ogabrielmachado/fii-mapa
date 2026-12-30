#!/bin/sh
# Validar o binding privado sem ativá-lo no deploy normal.
set -eu
cd "$(dirname "$0")"
config=$(mktemp ./wrangler.preview.XXXXXXXX.json)
trap 'unlink "$config"' EXIT
node - "$config" <<'JS'
const cfg=require('./wrangler.staging.json')
if(cfg.name!=='fii-mapa-v2-staging'||cfg.routes||cfg.route) process.exit(1)
cfg.vpc_services=[{binding:"OCI_HISTORICO", service_id:"01a2b12c-8463-7931-9ef0-fa7002b05c78"}]
require('fs').writeFileSync(process.argv[2],JSON.stringify(cfg))
JS
npx wrangler deploy --config "$config" --dry-run
