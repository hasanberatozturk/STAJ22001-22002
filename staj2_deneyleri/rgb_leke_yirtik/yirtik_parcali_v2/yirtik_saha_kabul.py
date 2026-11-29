"""Ayri tutulan son saha cekimlerinde yirtik modeli kabul testi."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
from ultralytics import YOLO

from yirtik_parcali_tahmin import gercek_etiket, resmi_tara


KOK = Path(__file__).resolve().parent
MODEL = KOK / "secilen_modeller" / "yirtik_best_parcali.pt"
KAYNAK = KOK / "kabul_testi_ayri_20260826_154600" / "ham"
ESIK = 0.25


def oran(pay, payda):
    return pay / payda if payda else 0.0


def main():
    model = YOLO(str(MODEL))
    tp = tn = fp = fn = 0
    for yol in sorted(KAYNAK.glob("*.jpg")):
        gercek = gercek_etiket(yol.stem)
        resim = cv2.imread(str(yol))
        tahmin, skor, _ = resmi_tara(model, resim, ESIK)
        if gercek == "YIRTIK" and tahmin == "YIRTIK": tp += 1
        elif gercek == "NORMAL" and tahmin == "NORMAL": tn += 1
        elif gercek == "NORMAL" and tahmin == "YIRTIK": fp += 1
        else: fn += 1
        print(f"{yol.name} | Gercek: {gercek} | Tahmin: {tahmin} | %{skor*100:.1f}")

    duyarlilik = oran(tp, tp + fn)
    ozgulluk = oran(tn, tn + fp)
    kesinlik = oran(tp, tp + fp)
    f1 = oran(2 * kesinlik * duyarlilik, kesinlik + duyarlilik)
    kabul = duyarlilik >= 0.80 and ozgulluk >= 0.90
    sonuc = {
        "esik": ESIK, "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "duyarlilik": duyarlilik, "ozgulluk": ozgulluk,
        "kesinlik": kesinlik, "f1": f1, "kabul": kabul,
    }
    (KOK / "yirtik_saha_kabul_sonucu.json").write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"SONUC: {'GECTI' if kabul else 'KALDI'} | Duyarlilik %{duyarlilik*100:.1f} | Ozgulluk %{ozgulluk*100:.1f}")
    raise SystemExit(0 if kabul else 2)


if __name__ == "__main__":
    main()
