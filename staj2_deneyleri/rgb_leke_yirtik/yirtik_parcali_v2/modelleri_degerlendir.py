"""Nihai leke ve yirtik modellerini kabul verisinde olcer ve karar esiklerini secer."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from ultralytics import YOLO


KOK = Path(__file__).resolve().parent
MODEL_KLASORU = KOK / "secilen_modeller"


def guvenli_bol(pay: int | float, payda: int | float) -> float:
    return float(pay / payda) if payda else 0.0


def metrikler(gercekler: list[int], tahminler: list[int]) -> dict[str, float | int]:
    tn = fp = fn = tp = 0
    for gercek, tahmin in zip(gercekler, tahminler):
        if gercek == 1 and tahmin == 1:
            tp += 1
        elif gercek == 0 and tahmin == 0:
            tn += 1
        elif gercek == 0 and tahmin == 1:
            fp += 1
        else:
            fn += 1

    kesinlik = guvenli_bol(tp, tp + fp)
    duyarlilik = guvenli_bol(tp, tp + fn)
    ozgulluk = guvenli_bol(tn, tn + fp)
    return {
        "dogruluk": guvenli_bol(tp + tn, len(gercekler)),
        "kesinlik": kesinlik,
        "duyarlilik": duyarlilik,
        "ozgulluk": ozgulluk,
        "f1": guvenli_bol(2 * kesinlik * duyarlilik, kesinlik + duyarlilik),
        "dengeli_dogruluk": (duyarlilik + ozgulluk) / 2,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
    }


def en_iyi_esik(gercekler: list[int], skorlar: list[float]) -> tuple[float, dict]:
    adaylar = sorted({0.01, 0.05, 0.10, *[round(x, 2) for x in np.arange(0.15, 0.96, 0.01)]})
    en_iyi = None
    for esik in adaylar:
        tahminler = [int(skor >= esik) for skor in skorlar]
        sonuc = metrikler(gercekler, tahminler)
        # Once dengeli dogruluk; esitlikte yanlis alarmi azalt, sonra kusur kacirmamayi koru.
        anahtar = (
            sonuc["dengeli_dogruluk"],
            sonuc["ozgulluk"],
            sonuc["duyarlilik"],
            esik,
        )
        if en_iyi is None or anahtar > en_iyi[0]:
            en_iyi = (anahtar, esik, sonuc)
    assert en_iyi is not None
    return en_iyi[1], en_iyi[2]


def yirtigi_degerlendir() -> dict:
    model = YOLO(MODEL_KLASORU / "yirtik_best_nihai.pt")
    resim_klasoru = KOK / "yirtik_dataset" / "images" / "val"
    etiket_klasoru = KOK / "yirtik_dataset" / "labels" / "val"
    kayitlar = []

    for resim in sorted(resim_klasoru.glob("*.jpg")):
        etiket = etiket_klasoru / f"{resim.stem}.txt"
        gercek = int(etiket.exists() and etiket.read_text(encoding="utf-8").strip() != "")
        sonuc = model.predict(source=str(resim), conf=0.001, imgsz=640, verbose=False)[0]
        skor = float(sonuc.boxes.conf.max().item()) if len(sonuc.boxes) else 0.0
        kayitlar.append({"resim": resim.name, "gercek": gercek, "skor": skor})

    esik, sonuc = en_iyi_esik(
        [x["gercek"] for x in kayitlar], [x["skor"] for x in kayitlar]
    )
    for kayit in kayitlar:
        kayit["tahmin"] = int(kayit["skor"] >= esik)
    csv_yaz(KOK / "yirtik_val_tahminleri.csv", kayitlar)
    return {"karar_esigi": esik, "ornek_sayisi": len(kayitlar), **sonuc}


def lekeyi_degerlendir() -> dict:
    model = YOLO(MODEL_KLASORU / "leke_best_nihai.pt")
    val_koku = KOK / "leke_dataset" / "val"
    kayitlar = []

    for sinif_adi, gercek in (("normal", 0), ("leke", 1)):
        for resim in sorted((val_koku / sinif_adi).glob("*.jpg")):
            sonuc = model.predict(source=str(resim), imgsz=640, verbose=False)[0]
            adlar = sonuc.names
            leke_indeksi = next(int(i) for i, ad in adlar.items() if ad == "leke")
            skor = float(sonuc.probs.data[leke_indeksi].item())
            kayitlar.append({"resim": resim.name, "gercek": gercek, "skor": skor})

    esik, sonuc = en_iyi_esik(
        [x["gercek"] for x in kayitlar], [x["skor"] for x in kayitlar]
    )
    for kayit in kayitlar:
        kayit["tahmin"] = int(kayit["skor"] >= esik)
    csv_yaz(KOK / "leke_val_tahminleri.csv", kayitlar)
    return {"karar_esigi": esik, "ornek_sayisi": len(kayitlar), **sonuc}


def csv_yaz(yol: Path, satirlar: list[dict]) -> None:
    with yol.open("w", encoding="utf-8-sig", newline="") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=["resim", "gercek", "skor", "tahmin"])
        yazici.writeheader()
        for satir in satirlar:
            yazici.writerow(satir)


def main() -> None:
    rapor = {
        "uyari": (
            "Bu sonuclar ayni cekim oturumlarindan ayrilan 15'er karelik ic kabul "
            "verisine aittir; bagimsiz saha testi degildir."
        ),
        "yirtik": yirtigi_degerlendir(),
        "leke": lekeyi_degerlendir(),
    }
    (KOK / "nihai_degerlendirme.json").write_text(
        json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(rapor, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
