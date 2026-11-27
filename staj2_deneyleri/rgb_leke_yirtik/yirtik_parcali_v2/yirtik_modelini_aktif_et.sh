#!/usr/bin/env bash
set -euo pipefail

KOK="/home/hasanberat/YIRTIK_PARCALI_V2_20260826"
KABUL="$KOK/yirtik_saha_kabul_sonucu.json"
YENI="$KOK/secilen_modeller/yirtik_best_parcali.pt"
AKTIF="$KOK/secilen_modeller/yirtik_best_nihai.pt"

python3 - "$KABUL" <<'PY'
import json
import sys
from pathlib import Path

yol = Path(sys.argv[1])
if not yol.exists():
    raise SystemExit("HATA: Kabul sonucu bulunamadi; model etkinlestirilmedi.")
sonuc = json.loads(yol.read_text(encoding="utf-8"))
if sonuc.get("kabul") is not True:
    raise SystemExit("HATA: Model kabul testini gecmedi; eski model korundu.")
PY

test -f "$YENI" || { echo "HATA: Yeni model bulunamadi: $YENI"; exit 1; }

if [[ -f "$AKTIF" ]]; then
    cp -p "$AKTIF" "$AKTIF.yedek_$(date +%Y%m%d_%H%M%S)"
fi
cp -p "$YENI" "$AKTIF"

echo "AKTIF MODEL: $AKTIF"
