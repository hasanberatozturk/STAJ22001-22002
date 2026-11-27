"""Nihai yirtik algilayici ve leke siniflandiricisini egitir."""

from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path


KOK = Path(__file__).resolve().parent
CIKTILAR = KOK / "egitimler"
os.environ.setdefault("YOLO_CONFIG_DIR", str(KOK / ".ultralytics"))
os.environ.setdefault("TORCH_HOME", str(KOK / ".torch"))

from ultralytics import YOLO


# Yirtik modeli onceki basarisiz yirtik modelinden degil, temiz COCO agirligindan baslar.
TEMIZ_YIRTIK = KOK.parent / "RGB_YOLO_YIRTIK_PILOT_20260824" / "yolo11n.pt"
# Yerel ortamda siniflandirma taban agirligi yok; mevcut leke modelini duzeltilmis dengeli
# veriyle dusuk ogrenme oraninda yeniden uyarlamak en guvenli cevrimdisi secenektir.
LEKE_BASLANGIC = KOK.parent / "SON_KABUL_DUZ_KUMAS_20260826" / "modeller" / "leke" / "leke_v2.pt"


def yirtik_egit() -> Path:
    model = YOLO(str(TEMIZ_YIRTIK))
    model.train(
        data=str(KOK / "yirtik_dataset.yaml"), epochs=80, imgsz=640, batch=4,
        device="cpu", workers=0, project=str(CIKTILAR), name="yirtik_nihai",
        exist_ok=True, seed=42, deterministic=True, patience=20, lr0=0.002,
        hsv_h=0.005, hsv_s=0.12, hsv_v=0.10, degrees=1.0, translate=0.03,
        scale=0.08, fliplr=0.5, mosaic=0.10, mixup=0.0, close_mosaic=10,
    )
    return CIKTILAR / "yirtik_nihai" / "weights" / "best.pt"


def leke_egit() -> Path:
    model = YOLO(str(LEKE_BASLANGIC))
    model.train(
        data=str(KOK / "leke_dataset"), epochs=45, imgsz=640, batch=4,
        device="cpu", workers=0, project=str(CIKTILAR), name="leke_nihai",
        exist_ok=True, seed=42, deterministic=True, patience=12, lr0=0.0003,
        hsv_h=0.005, hsv_s=0.10, hsv_v=0.08, degrees=1.0, translate=0.02,
        scale=0.06, fliplr=0.5,
    )
    return CIKTILAR / "leke_nihai" / "weights" / "best.pt"


def ana() -> None:
    ayrac = argparse.ArgumentParser()
    ayrac.add_argument("--model", choices=("yirtik", "leke", "ikisi"), default="ikisi")
    args = ayrac.parse_args()
    secilen = KOK / "secilen_modeller"
    secilen.mkdir(exist_ok=True)

    if args.model in ("yirtik", "ikisi"):
        sonuc = yirtik_egit()
        shutil.copy2(sonuc, secilen / "yirtik_best_nihai.pt")
        print("Yirtik modeli:", secilen / "yirtik_best_nihai.pt")
    if args.model in ("leke", "ikisi"):
        sonuc = leke_egit()
        shutil.copy2(sonuc, secilen / "leke_best_nihai.pt")
        print("Leke modeli:", secilen / "leke_best_nihai.pt")


if __name__ == "__main__":
    ana()
