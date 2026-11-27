"""Buyuk goruntuleri ortusmeli parcalarla tarayan yirtik tahmini."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO


KOK = Path(__file__).resolve().parent
VARSAYILAN_MODEL = KOK / "secilen_modeller" / "yirtik_best_parcali.pt"
PARCA = 768
ADIM = 576


def konumlar(uzunluk: int) -> list[int]:
    if uzunluk <= PARCA:
        return [0]
    degerler = list(range(0, uzunluk - PARCA + 1, ADIM))
    son = uzunluk - PARCA
    if degerler[-1] != son:
        degerler.append(son)
    return degerler


def gercek_etiket(ad: str) -> str:
    ad = ad.lower()
    return "YIRTIK" if "yirtik" in ad else "NORMAL"


def nms(kutular, skorlar):
    if not kutular:
        return []
    xywh = [[x1, y1, x2 - x1, y2 - y1] for x1, y1, x2, y2 in kutular]
    secilen = cv2.dnn.NMSBoxes(xywh, skorlar, score_threshold=0.01, nms_threshold=0.45)
    if len(secilen) == 0:
        return []
    return [int(i) for i in np.asarray(secilen).reshape(-1)]


def resmi_tara(model, resim, esik: float):
    h, w = resim.shape[:2]
    kutular, skorlar = [], []
    for ust in konumlar(h):
        for sol in konumlar(w):
            parca = resim[ust : ust + PARCA, sol : sol + PARCA]
            sonuc = model.predict(parca, imgsz=640, conf=0.01, iou=0.45, verbose=False)[0]
            for kutu in sonuc.boxes:
                x1, y1, x2, y2 = kutu.xyxy[0].cpu().numpy().tolist()
                kutular.append([int(x1 + sol), int(y1 + ust), int(x2 + sol), int(y2 + ust)])
                skorlar.append(float(kutu.conf[0]))
    secilen = nms(kutular, skorlar)
    nihai = [(kutular[i], skorlar[i]) for i in secilen]
    en_yuksek = max((s for _, s in nihai), default=0.0)
    tahmin = "YIRTIK" if en_yuksek >= esik else "NORMAL"
    return tahmin, en_yuksek, nihai


def resimleri_bul(kaynak: Path):
    if kaynak.is_file():
        return [kaynak]
    uzantilar = {".jpg", ".jpeg", ".png", ".bmp"}
    return [p for p in sorted(kaynak.rglob("*")) if p.suffix.lower() in uzantilar]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kaynak", type=Path)
    ap.add_argument("--model", type=Path, default=VARSAYILAN_MODEL)
    ap.add_argument("--esik", type=float, default=0.25)
    ap.add_argument("--cikti", type=Path, default=KOK / "parcali_tahmin_sonuclari")
    args = ap.parse_args()

    if not args.model.exists():
        raise FileNotFoundError(f"Model bulunamadi: {args.model}")
    resimler = resimleri_bul(args.kaynak)
    if not resimler:
        raise FileNotFoundError(f"Resim bulunamadi: {args.kaynak}")
    args.cikti.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(args.model))
    satirlar = []

    for yol in resimler:
        resim = cv2.imread(str(yol))
        if resim is None:
            continue
        gercek = gercek_etiket(yol.stem)
        tahmin, skor, kutular = resmi_tara(model, resim, args.esik)
        durum = "DOGRU" if gercek == tahmin else "YANLIS"
        print(f"{yol.name} | Gercek: {gercek} | Tahmin: {tahmin} | Yirtik: %{skor*100:.1f} | {durum}")
        for (x1, y1, x2, y2), kutu_skoru in kutular:
            if kutu_skoru < args.esik:
                continue
            cv2.rectangle(resim, (x1, y1), (x2, y2), (0, 0, 255), 3)
            cv2.putText(resim, f"YIRTIK %{kutu_skoru*100:.0f}", (x1, max(25, y1-8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)
        cv2.imwrite(str(args.cikti / yol.name), resim)
        satirlar.append([yol.name, gercek, tahmin, skor, durum])

    with (args.cikti / "yirtik_tahminleri.csv").open("w", newline="", encoding="utf-8-sig") as f:
        yazici = csv.writer(f)
        yazici.writerow(["dosya", "gercek", "tahmin", "yirtik_skoru", "durum"])
        yazici.writerows(satirlar)


if __name__ == "__main__":
    main()
