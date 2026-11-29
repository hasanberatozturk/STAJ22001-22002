#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
    echo "Kullanim: ./calistir.sh GORUNTU_VEYA_KLASOR [CIKTI_KLASORU]"
    exit 1
fi

source "$HOME/WP8_RPI_model_testi_20260819/.venv/bin/activate"

KAYNAK="$1"
CIKTI="${2:-nihai_tahmin_sonuclari}"

python3 nihai_kabul_tahmini.py "$KAYNAK" --cikti "$CIKTI"
