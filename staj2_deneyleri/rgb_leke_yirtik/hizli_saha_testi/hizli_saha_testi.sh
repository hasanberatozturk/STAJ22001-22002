#!/usr/bin/env bash
set -euo pipefail

source "$HOME/WP8_RPI_model_testi_20260819/.venv/bin/activate"
python3 "$(dirname "$0")/hizli_saha_testi.py"
