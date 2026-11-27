"""Tek RGB goruntusunu siniflandirir ve canli test kaydina ekler."""

from __future__ import annotations

import argparse
import csv
import os
import time
from datetime import datetime
from pathlib import Path


BETIK_DIZINI = Path(__file__).resolve().parent
os.environ.setdefault("YOLO_CONFIG_DIR", str(BETIK_DIZINI / ".ultralytics"))
os.environ.setdefault("TORCH_HOME", str(BETIK_DIZINI / ".torch"))


ALANLAR = [
    "zaman",
    "kumas_kodu",
    "resim",
    "gercek",
    "tahmin",
    "v1_leke_olasiligi",
    "v2_leke_olasiligi",
    "leke_olasiligi",
    "dogru",
    "islem_suresi_ms",
]


def tek_model_olasiligi(model_yolu: Path, resim_yolu: Path) -> float:
    try:
        from ultralytics import YOLO
    except ImportError as hata:
        raise SystemExit(
            "HATA: ultralytics kurulu degil. Dogru sanal ortami etkinlestirin."
        ) from hata

    model = YOLO(str(model_yolu))
    sonuc = model.predict(str(resim_yolu), imgsz=640, verbose=False)[0]

    adlar = sonuc.names
    leke_indeksi = next(
        (int(indeks) for indeks, ad in adlar.items() if str(ad).lower() == "leke"),
        None,
    )
    if leke_indeksi is None:
        raise SystemExit(f"HATA: Model siniflarinda 'leke' yok: {adlar}")

    return float(sonuc.probs.data[leke_indeksi])


def olasiligi_bul(
    model_v1: Path,
    model_v2: Path,
    resim_yolu: Path,
) -> tuple[float, float, float, float]:
    baslangic = time.perf_counter()
    v1 = tek_model_olasiligi(model_v1, resim_yolu)
    v2 = tek_model_olasiligi(model_v2, resim_yolu)
    ortalama = (v1 + v2) / 2.0
    sure_ms = (time.perf_counter() - baslangic) * 1000
    return v1, v2, ortalama, sure_ms


def kaydet(csv_yolu: Path, satir: dict[str, object]) -> None:
    csv_yolu.parent.mkdir(parents=True, exist_ok=True)
    yeni = not csv_yolu.exists()
    with csv_yolu.open("a", encoding="utf-8-sig", newline="") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=ALANLAR)
        if yeni:
            yazici.writeheader()
        yazici.writerow(satir)


def ozet_yaz(csv_yolu: Path) -> None:
    if not csv_yolu.exists():
        print("Henuz test sonucu yok.")
        return

    with csv_yolu.open("r", encoding="utf-8-sig", newline="") as dosya:
        satirlar = list(csv.DictReader(dosya))

    tp = sum(s["gercek"] == "LEKE" and s["tahmin"] == "LEKE" for s in satirlar)
    tn = sum(s["gercek"] == "NORMAL" and s["tahmin"] == "NORMAL" for s in satirlar)
    fp = sum(s["gercek"] == "NORMAL" and s["tahmin"] == "LEKE" for s in satirlar)
    fn = sum(s["gercek"] == "LEKE" and s["tahmin"] == "NORMAL" for s in satirlar)
    toplam = len(satirlar)
    dogruluk = (tp + tn) / toplam if toplam else 0.0
    kesinlik = tp / (tp + fp) if tp + fp else 0.0
    duyarlilik = tp / (tp + fn) if tp + fn else 0.0
    ozgulluk = tn / (tn + fp) if tn + fp else 0.0

    print("\n" + "=" * 58)
    print("CANLI LEKE TESTI OZETI")
    print(f"Toplam: {toplam} | Dogru: {tp + tn} | Yanlis: {fp + fn}")
    print(f"Dogruluk : %{dogruluk * 100:.2f}")
    print(f"Kesinlik : %{kesinlik * 100:.2f}")
    print(f"Duyarlilik: %{duyarlilik * 100:.2f}")
    print(f"Ozgulluk : %{ozgulluk * 100:.2f}")
    print(f"TN={tn} FP={fp} FN={fn} TP={tp}")
    print("=" * 58)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-v1", type=Path, required=True)
    parser.add_argument("--model-v2", type=Path, required=True)
    parser.add_argument("--resim", type=Path)
    parser.add_argument("--gercek", choices=("NORMAL", "LEKE"))
    parser.add_argument("--kumas", default="K000")
    parser.add_argument("--csv", type=Path, required=True)
    # V1 ve dengeli-zor-ornek V2 modellerinin ortalama skoru kullanilir.
    # Esik, egitim disinda tutulan 35 goruntude secildi.
    parser.add_argument("--esik", type=float, default=0.36)
    parser.add_argument("--ozet", action="store_true")
    args = parser.parse_args()

    if args.ozet:
        ozet_yaz(args.csv)
        return
    if args.resim is None or args.gercek is None:
        parser.error("Tahmin icin --resim ve --gercek zorunludur.")
    if not args.model_v1.is_file():
        raise SystemExit(f"HATA: V1 model bulunamadi: {args.model_v1}")
    if not args.model_v2.is_file():
        raise SystemExit(f"HATA: V2 model bulunamadi: {args.model_v2}")
    if not args.resim.is_file():
        raise SystemExit(f"HATA: Resim bulunamadi: {args.resim}")

    v1, v2, olasilik, sure_ms = olasiligi_bul(
        args.model_v1,
        args.model_v2,
        args.resim,
    )
    tahmin = "LEKE" if olasilik >= args.esik else "NORMAL"
    dogru = tahmin == args.gercek
    kaydet(
        args.csv,
        {
            "zaman": datetime.now().astimezone().isoformat(timespec="seconds"),
            "kumas_kodu": args.kumas,
            "resim": str(args.resim),
            "gercek": args.gercek,
            "tahmin": tahmin,
            "v1_leke_olasiligi": f"{v1:.8f}",
            "v2_leke_olasiligi": f"{v2:.8f}",
            "leke_olasiligi": f"{olasilik:.8f}",
            "dogru": int(dogru),
            "islem_suresi_ms": f"{sure_ms:.1f}",
        },
    )

    print("\nTahmin:", tahmin)
    print(f"V1 leke skoru: %{v1 * 100:.2f}")
    print(f"V2 leke skoru: %{v2 * 100:.2f}")
    print(f"Ortalama leke skoru: %{olasilik * 100:.2f}")
    print("Gercek:", args.gercek)
    print("Sonuc:", "DOGRU" if dogru else "YANLIS")


if __name__ == "__main__":
    main()
