#!/bin/sh
# Executar com Node 24 e o ambiente Python do ETL ativo.
set -eu
cd "$(dirname "$0")/.."
if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--navegador" ]; }; then
    echo "Uso: sh scripts/validar_v2.sh [--navegador]" >&2
    exit 2
fi
if [ "$#" -eq 1 ]; then
    python -c 'from playwright.sync_api import sync_playwright; import sys; sys.exit(0 if __debug__ else "Desative a otimização Python para testar as asserções")'
    test -x /usr/bin/chromium || { echo "Instale o Chromium em /usr/bin/chromium" >&2; exit 1; }
    export VITE_ADSENSE_ATIVO=0
fi
(cd etl && python -m unittest)
PYTHONPATH=etl python -m unittest postgres.test_limite_geo
python -m unittest postgres.test_ensaio_externo postgres.test_rotinas postgres.test_lote_geo postgres.test_rodada postgres.test_atualizar_lote postgres.test_atualizar_analisador
python -m unittest discover -s tests -p 'test_*.py'
python tests/ativos_staging.py
node --test tests/*.mjs
(cd worker && npm test -- --run && npx tsc --noEmit)
(cd frontend && npm run build)
sh worker/staging.sh --dry-run
if [ "$#" -eq 1 ]; then
    for teste in institucional cobertura_fundo mapa_mobile publicidade saida; do
        echo "Chromium — $teste"
        python "tests/$teste.py"
    done
    echo "Chromium — recuperação em rede lenta"
    python tests/mapa_mobile.py --lento
fi
echo "Validação local da V2 concluída sem publicação."
