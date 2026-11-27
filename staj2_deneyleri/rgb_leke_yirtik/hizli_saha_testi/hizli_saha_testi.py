#!/usr/bin/env python3
"""Her çekimden hemen sonra leke/yırtık sonucunu gösteren hızlı saha testi."""

from __future__ import annotations

import csv
import subprocess
from datetime import datetime
from pathlib import Path

import cv2
from ultralytics import YOLO


MODEL_KOKU = Path.home() / "SON_KABUL_PI_CALISMA_20260826"
CIKTI_KOKU = Path.home() / "HIZLI_SAHA_TESTLERI"
LEKE_ESIGI = 0.58
YIRTIK_ESIGI = 0.61

ETIKETLER = {
    "0": "NORMAL",
    "1": "LEKE",
    "2": "YIRTIK",
    "3": "LEKE+YIRTIK",
}


def leke_skoru(model: YOLO, resim: Path) -> float:
    sonuc = model.predict(source=str(resim), imgsz=640, verbose=False)[0]
    indeks = next(int(i) for i, ad in sonuc.names.items() if ad == "leke")
    return float(sonuc.probs.data[indeks].item())


def yirtik_sonucu(model: YOLO, resim: Path) -> tuple[float, list[list[float]]]:
    sonuc = model.predict(source=str(resim), conf=0.001, imgsz=640, verbose=False)[0]
    if len(sonuc.boxes) == 0:
        return 0.0, []
    skorlar = [float(x) for x in sonuc.boxes.conf.cpu().tolist()]
    kutular = sonuc.boxes.xyxy.cpu().tolist()
    return max(skorlar), [
        kutu for kutu, skor in zip(kutular, skorlar) if skor >= YIRTIK_ESIGI
    ]


def karar_ver(leke: float, yirtik: float) -> str:
    leke_var = leke >= LEKE_ESIGI
    yirtik_var = yirtik >= YIRTIK_ESIGI
    if leke_var and yirtik_var:
        return "LEKE+YIRTIK"
    if leke_var:
        return "LEKE"
    if yirtik_var:
        return "YIRTIK"
    return "NORMAL"


def onizleme_kaydet(
    kaynak: Path,
    hedef: Path,
    tahmin: str,
    leke: float,
    yirtik: float,
    kutular: list[list[float]],
) -> None:
    goruntu = cv2.imread(str(kaynak))
    if goruntu is None:
        return
    for x1, y1, x2, y2 in kutular:
        cv2.rectangle(goruntu, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 4)
    yazi = f"{tahmin} | L %{leke * 100:.1f} | Y %{yirtik * 100:.1f}"
    cv2.rectangle(goruntu, (0, 0), (min(850, goruntu.shape[1]), 58), (0, 0, 0), -1)
    cv2.putText(goruntu, yazi, (12, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (0, 255, 255), 2)
    cv2.imwrite(str(hedef), goruntu)


def csvye_ekle(csv_yolu: Path, satir: dict[str, object]) -> None:
    yeni = not csv_yolu.exists()
    with csv_yolu.open("a", encoding="utf-8-sig", newline="") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=list(satir))
        if yeni:
            yazici.writeheader()
        yazici.writerow(satir)


def main() -> None:
    model_klasoru = MODEL_KOKU / "secilen_modeller"
    leke_modeli = YOLO(model_klasoru / "leke_best_nihai.pt")
    yirtik_modeli = YOLO(model_klasoru / "yirtik_best_nihai.pt")

    oturum = CIKTI_KOKU / datetime.now().strftime("%Y%m%d_%H%M%S")
    ham = oturum / "ham"
    sonuc = oturum / "sonuc"
    ham.mkdir(parents=True)
    sonuc.mkdir()
    csv_yolu = oturum / "saha_sonuclari.csv"
    sira = 0

    while True:
        print("\n0=NORMAL  1=LEKE  2=YIRTIK  3=LEKE+YIRTIK  q=BITIR")
        secim = input("Gercek: ").strip().lower()
        if secim == "q":
            break
        if secim not in ETIKETLER:
            continue

        kumas = input("Kumas kodu (krem/siyah/yesil/mavi): ").strip().lower() or "kumas"
        input("Hazirsa Enter: ")
        sira += 1
        gercek = ETIKETLER[secim]
        ad = f"{sira:03d}_{kumas}_{gercek.lower().replace('+', '_')}.jpg"
        resim = ham / ad

        cekim = subprocess.run(
            ["rpicam-still", "--zsl", "--nopreview", "-t", "900", "-o", str(resim)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if cekim.returncode != 0 or not resim.exists():
            print("SONUC  : CEKIM HATASI")
            continue

        leke = leke_skoru(leke_modeli, resim)
        yirtik, kutular = yirtik_sonucu(yirtik_modeli, resim)
        tahmin = karar_ver(leke, yirtik)
        dogru = tahmin == gercek

        onizleme_kaydet(resim, sonuc / ad, tahmin, leke, yirtik, kutular)
        csvye_ekle(csv_yolu, {
            "sira": sira,
            "kumas": kumas,
            "gercek": gercek,
            "tahmin": tahmin,
            "sonuc": "DOGRU" if dogru else "YANLIS",
            "leke_skoru": round(leke, 6),
            "yirtik_skoru": round(yirtik, 6),
            "resim": str(resim),
        })

        print("------------------------------")
        print(f"GERCEK : {gercek}")
        print(f"TAHMIN : {tahmin}")
        print(f"LEKE   : %{leke * 100:.1f}")
        print(f"YIRTIK : %{yirtik * 100:.1f}")
        print(f"SONUC  : {'DOGRU' if dogru else 'YANLIS'}")

    arsiv = Path.home() / f"{oturum.name}_HIZLI_SAHA_TESTI.tar.gz"
    subprocess.run(["tar", "-czf", str(arsiv), "-C", str(oturum.parent), oturum.name], check=True)
    print(f"\nARSIV: {arsiv}")


if __name__ == "__main__":
    main()
