"""Hazirlanan veri paketinin yapisal ve etiket tutarliligini denetler."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


KOK = Path(__file__).resolve().parent


def ozet(yol: Path) -> str:
    return hashlib.sha256(yol.read_bytes()).hexdigest()


def yirtik_verisini_dogrula() -> dict[str, object]:
    veri = KOK / "yirtik_dataset"
    sayilar: dict[str, object] = {}
    karmalar: dict[str, set[str]] = {"train": set(), "val": set()}

    for split in ("train", "val"):
        resimler = sorted((veri / "images" / split).glob("*.jpg"))
        etiketler = sorted((veri / "labels" / split).glob("*.txt"))
        if len(resimler) != len(etiketler):
            raise RuntimeError(f"{split}: resim/etiket sayisi esit degil.")

        kutu_sayisi = 0
        pozitif = 0
        for resim in resimler:
            etiket = veri / "labels" / split / f"{resim.stem}.txt"
            satirlar = [s for s in etiket.read_text(encoding="utf-8").splitlines() if s.strip()]
            pozitif += bool(satirlar)
            kutu_sayisi += len(satirlar)
            karmalar[split].add(ozet(resim))
            for satir in satirlar:
                parcalar = satir.split()
                if len(parcalar) != 5 or parcalar[0] != "0":
                    raise RuntimeError(f"Gecersiz etiket satiri: {etiket}: {satir}")
                x, y, w, h = map(float, parcalar[1:])
                if not all(0.0 < deger <= 1.0 for deger in (x, y, w, h)):
                    raise RuntimeError(f"Etiket 0-1 disinda: {etiket}: {satir}")
                if x - w / 2 < 0 or x + w / 2 > 1 or y - h / 2 < 0 or y + h / 2 > 1:
                    raise RuntimeError(f"Kutu goruntu disina tasiyor: {etiket}: {satir}")

        sayilar[split] = {
            "goruntu": len(resimler),
            "pozitif_goruntu": pozitif,
            "negatif_goruntu": len(resimler) - pozitif,
            "kutu": kutu_sayisi,
        }

    kesisim = karmalar["train"] & karmalar["val"]
    if kesisim:
        raise RuntimeError(f"Train/val arasinda {len(kesisim)} birebir ayni goruntu var.")
    return sayilar


def leke_verisini_dogrula() -> dict[str, dict[str, int]]:
    veri = KOK / "leke_dataset"
    sonuc: dict[str, dict[str, int]] = {}
    karmalar: dict[str, set[str]] = {"train": set(), "val": set()}
    for split in ("train", "val"):
        sayac = Counter()
        for sinif in ("normal", "leke"):
            resimler = sorted((veri / split / sinif).glob("*.jpg"))
            sayac[sinif] = len(resimler)
            karmalar[split].update(ozet(resim) for resim in resimler)
        sonuc[split] = dict(sayac)
    if karmalar["train"] & karmalar["val"]:
        raise RuntimeError("Leke train/val arasinda birebir ayni goruntu var.")
    return sonuc


def indeks_dogrula() -> int:
    with (KOK / "veri_indeksi.csv").open("r", encoding="utf-8-sig", newline="") as dosya:
        satirlar = list(csv.DictReader(dosya))
    if len(satirlar) != 45:
        raise RuntimeError(f"Indekste 45 yerine {len(satirlar)} kayit var.")
    if len({satir["resim"] for satir in satirlar}) != len(satirlar):
        raise RuntimeError("Indekste yinelenen dosya adi var.")
    return len(satirlar)


def ana() -> None:
    rapor = {
        "indeks_kaydi": indeks_dogrula(),
        "yirtik": yirtik_verisini_dogrula(),
        "leke": leke_verisini_dogrula(),
        "durum": "GECTI",
    }
    hedef = KOK / "paket_dogrulama.json"
    hedef.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rapor, ensure_ascii=False, indent=2))
    print("Paket dogrulandi:", hedef)


if __name__ == "__main__":
    ana()
