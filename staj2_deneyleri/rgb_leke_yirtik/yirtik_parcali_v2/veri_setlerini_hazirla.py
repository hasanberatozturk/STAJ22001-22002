"""Nihai leke/yirtik veri setlerini temiz ve tekrar uretilebilir bicimde hazirlar."""

from __future__ import annotations

import csv
import hashlib
import shutil
from pathlib import Path


KOK = Path(__file__).resolve().parent
ESKI_KAYNAK = KOK.parent / "SON_KABUL_ANALIZ_20260826" / "20260826_094702" / "resimler"
YENI_KREM = KOK / "kaynaklar" / "krem_ascii"

# Kutular yalnizca gercek acilmayi kapsar; golge ve kumas kivrimi kutuya alinmaz.
# Bicim: merkez_x, merkez_y, genislik, yukseklik (0-1 araliginda).
YIRTIK_KUTULARI = {
    "SIYAH_Y": [(0.532, 0.304, 0.035, 0.140), (0.610, 0.714, 0.055, 0.055)],
    "YESIL_Y": [(0.481, 0.482, 0.045, 0.110), (0.718, 0.352, 0.035, 0.065)],
    "MAVI_LY": [(0.569, 0.285, 0.030, 0.060), (0.447, 0.485, 0.025, 0.060)],
    "KREM_YENI": [(0.459, 0.350, 0.040, 0.155), (0.690, 0.465, 0.075, 0.075)],
}


def temizle(yol: Path) -> None:
    if yol.exists():
        shutil.rmtree(yol)
    yol.mkdir(parents=True)


def sha256(yol: Path) -> str:
    ozet = hashlib.sha256()
    with yol.open("rb") as dosya:
        for parca in iter(lambda: dosya.read(1024 * 1024), b""):
            ozet.update(parca)
    return ozet.hexdigest()


def eski_grup(resim: Path) -> str:
    return resim.stem.rsplit("_", 1)[0]


def kayitlari_topla() -> list[dict[str, object]]:
    kayitlar: list[dict[str, object]] = []

    for resim in sorted(ESKI_KAYNAK.glob("*.jpg")):
        grup = eski_grup(resim)
        # Onceki krem yirtik zayif/belirsizdi; yeni belirgin cekimlerle degistirildi.
        if grup == "KREM_Y":
            continue
        sira = int(resim.stem.rsplit("_", 1)[1])
        leke = "_L1" in grup or "_L2" in grup or grup == "MAVI_LY"
        yirtik = grup.endswith("_Y") or grup == "MAVI_LY"
        kayitlar.append({
            "resim": resim,
            "ad": resim.name,
            "grup": grup,
            "sira": sira,
            "leke": leke,
            "yirtik": yirtik,
        })

    for sinif, grup, leke, yirtik in (
        ("normal", "KREM_YENI_N", False, False),
        ("yirtik", "KREM_YENI", False, True),
    ):
        for resim in sorted((YENI_KREM / sinif).glob("*.jpg")):
            sira = int(resim.stem.rsplit("_", 1)[1])
            kayitlar.append({
                "resim": resim,
                "ad": f"{grup}_{sira:02d}.jpg",
                "grup": grup,
                "sira": sira,
                "leke": leke,
                "yirtik": yirtik,
            })
    return kayitlar


def yirtik_verisini_yaz(kayitlar: list[dict[str, object]]) -> None:
    hedef = KOK / "yirtik_dataset"
    temizle(hedef)
    for kayit in kayitlar:
        # Ayni kumaş ve oturumdan 01/02 egitim, 03 dogrulama.
        split = "val" if kayit["sira"] == 3 else "train"
        resim_hedef = hedef / "images" / split / str(kayit["ad"])
        etiket_hedef = hedef / "labels" / split / (Path(str(kayit["ad"])).stem + ".txt")
        resim_hedef.parent.mkdir(parents=True, exist_ok=True)
        etiket_hedef.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(kayit["resim"]), resim_hedef)
        kutular = YIRTIK_KUTULARI.get(str(kayit["grup"]), [])
        etiket_hedef.write_text(
            "".join(f"0 {x:.6f} {y:.6f} {w:.6f} {h:.6f}\n" for x, y, w, h in kutular),
            encoding="utf-8",
        )

    (KOK / "yirtik_dataset.yaml").write_text(
        f'path: "{hedef.as_posix()}"\ntrain: images/train\nval: images/val\nnames:\n  0: yirtik\n',
        encoding="utf-8",
    )


def leke_verisini_yaz(kayitlar: list[dict[str, object]]) -> None:
    hedef = KOK / "leke_dataset"
    temizle(hedef)
    for kayit in kayitlar:
        split = "val" if kayit["sira"] == 3 else "train"
        sinif = "leke" if kayit["leke"] else "normal"
        klasor = hedef / split / sinif
        klasor.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(kayit["resim"]), klasor / str(kayit["ad"]))


def indeksi_yaz(kayitlar: list[dict[str, object]]) -> None:
    with (KOK / "veri_indeksi.csv").open("w", newline="", encoding="utf-8-sig") as dosya:
        yaz = csv.writer(dosya)
        yaz.writerow(["resim", "grup", "split", "leke", "yirtik", "kutu", "sha256"])
        for kayit in kayitlar:
            split = "val" if kayit["sira"] == 3 else "train"
            kutu = len(YIRTIK_KUTULARI.get(str(kayit["grup"]), []))
            yaz.writerow([
                kayit["ad"], kayit["grup"], split, int(bool(kayit["leke"])),
                int(bool(kayit["yirtik"])), kutu, sha256(Path(kayit["resim"])),
            ])


def dogrula(kayitlar: list[dict[str, object]]) -> None:
    if len(kayitlar) != 45:
        raise RuntimeError(f"45 goruntu bekleniyordu, {len(kayitlar)} bulundu.")
    yinelenen = len(kayitlar) - len({sha256(Path(k["resim"])) for k in kayitlar})
    if yinelenen:
        print(f"UYARI: Ayni oturumdan {yinelenen} birebir ayni goruntu bulundu.")

    for split in ("train", "val"):
        secim = [k for k in kayitlar if ("val" if k["sira"] == 3 else "train") == split]
        leke = sum(bool(k["leke"]) for k in secim)
        yirtik = sum(bool(k["yirtik"]) for k in secim)
        print(f"{split}: {len(secim)} goruntu | leke={leke} | yirtik={yirtik}")


def ana() -> None:
    if not ESKI_KAYNAK.is_dir() or not YENI_KREM.is_dir():
        raise FileNotFoundError("Kaynak veri klasorlerinden biri bulunamadi.")
    kayitlar = kayitlari_topla()
    dogrula(kayitlar)
    yirtik_verisini_yaz(kayitlar)
    leke_verisini_yaz(kayitlar)
    indeksi_yaz(kayitlar)
    print("Nihai veri setleri hazirlandi.")


if __name__ == "__main__":
    ana()
