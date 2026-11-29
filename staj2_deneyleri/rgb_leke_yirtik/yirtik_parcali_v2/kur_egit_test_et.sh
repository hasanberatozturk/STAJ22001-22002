#!/usr/bin/env bash
set -euo pipefail

cd /home/hasanberat/YIRTIK_PARCALI_V2_20260826
source /home/hasanberat/WP8_RPI_model_testi_20260819/.venv/bin/activate

echo "1/4 Parca veri seti hazirlaniyor..."
python3 yirtik_parca_verisini_hazirla.py

echo "2/4 Yirtik modeli egitiliyor..."
python3 yirtik_parcali_egit.py

echo "3/4 Ayri saha kabul testi yapiliyor..."
python3 yirtik_saha_kabul.py

echo "4/4 Kabul edilen model etkinlestiriliyor..."
./yirtik_modelini_aktif_et.sh

echo "YIRTIK MODELI KABUL TESTINI GECTI VE ETKINLESTIRILDI."
