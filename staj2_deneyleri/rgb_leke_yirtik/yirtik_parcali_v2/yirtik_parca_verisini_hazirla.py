"""Yirtik veri setini yuksek cozunurluklu, ortusmeli parcalara donusturur."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image


KOK = Path(__file__).resolve().parent
KAYNAK = KOK / "yirtik_dataset"
HEDEF = KOK / "yirtik_parca_dataset"
PARCA = 768
ADIM = 576
NEGATIF_ORANI = 2


def konumlar(uzunluk: int) -> list[int]:
    if uzunluk <= PARCA:
        return [0]
    degerler = list(range(0, uzunluk - PARCA + 1, ADIM))
    son = uzunluk - PARCA
    if degerler[-1] != son:
        degerler.append(son)
    return degerler


def etiketleri_oku(dosya: Path, genislik: int, yukseklik: int):
    kutular = []
    if not dosya.exists():
        return kutular
    for satir in dosya.read_text(encoding="utf-8").splitlines():
        if not satir.strip():
            continue
        sinif, xc, yc, bw, bh = map(float, satir.split())
        kutular.append(
            (
                int(sinif),
                (xc - bw / 2) * genislik,
                (yc - bh / 2) * yukseklik,
                (xc + bw / 2) * genislik,
                (yc + bh / 2) * yukseklik,
            )
        )
    return kutular


def parcaya_cevir(kutular, sol: int, ust: int):
    sonuc = []
    sag, alt = sol + PARCA, ust + PARCA
    for sinif, x1, y1, x2, y2 in kutular:
        merkez_x, merkez_y = (x1 + x2) / 2, (y1 + y2) / 2
        if not (sol <= merkez_x < sag and ust <= merkez_y < alt):
            continue
        cx1, cy1 = max(x1, sol), max(y1, ust)
        cx2, cy2 = min(x2, sag), min(y2, alt)
        if cx2 - cx1 < 3 or cy2 - cy1 < 3:
            continue
        sonuc.append(
            (
                sinif,
                ((cx1 + cx2) / 2 - sol) / PARCA,
                ((cy1 + cy2) / 2 - ust) / PARCA,
                (cx2 - cx1) / PARCA,
                (cy2 - cy1) / PARCA,
            )
        )
    return sonuc


def anahtar(yol: Path) -> str:
    return hashlib.sha256(str(yol).encode("utf-8")).hexdigest()


def split_hazirla(split: str) -> dict:
    adaylar = []
    for resim_yolu in sorted((KAYNAK / "images" / split).glob("*.jpg")):
        with Image.open(resim_yolu) as resim:
            resim = resim.convert("RGB")
            w, h = resim.size
            etiket_yolu = KAYNAK / "labels" / split / f"{resim_yolu.stem}.txt"
            kutular = etiketleri_oku(etiket_yolu, w, h)
            for ust in konumlar(h):
                for sol in konumlar(w):
                    parca_etiketleri = parcaya_cevir(kutular, sol, ust)
                    ad = f"{resim_yolu.stem}__x{sol:04d}_y{ust:04d}"
                    adaylar.append((resim_yolu, sol, ust, ad, parca_etiketleri))

    pozitif = [a for a in adaylar if a[4]]
    negatif = sorted((a for a in adaylar if not a[4]), key=lambda a: anahtar(Path(a[3])))
    negatif_limit = max(len(pozitif) * NEGATIF_ORANI, 12 if split == "train" else 6)
    secilenler = pozitif + negatif[:negatif_limit]

    resim_hedef = HEDEF / "images" / split
    etiket_hedef = HEDEF / "labels" / split
    resim_hedef.mkdir(parents=True, exist_ok=True)
    etiket_hedef.mkdir(parents=True, exist_ok=True)

    for kaynak, sol, ust, ad, parca_etiketleri in secilenler:
        with Image.open(kaynak) as resim:
            parca = resim.convert("RGB").crop((sol, ust, sol + PARCA, ust + PARCA))
            parca.save(resim_hedef / f"{ad}.jpg", quality=94)
        satirlar = [
            f"{sinif} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}"
            for sinif, xc, yc, bw, bh in parca_etiketleri
        ]
        (etiket_hedef / f"{ad}.txt").write_text("\n".join(satirlar), encoding="utf-8")

    return {
        "split": split,
        "pozitif_parca": len(pozitif),
        "negatif_parca": len(secilenler) - len(pozitif),
        "toplam": len(secilenler),
    }


def main():
    if not KAYNAK.exists():
        raise FileNotFoundError(f"Kaynak veri seti bulunamadi: {KAYNAK}")
    ozetler = [split_hazirla(split) for split in ("train", "val")]
    yaml = (
        f"path: {HEDEF.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "names:\n  0: yirtik\n"
    )
    (KOK / "yirtik_parca_dataset.yaml").write_text(yaml, encoding="utf-8")
    (KOK / "yirtik_parca_ozeti.json").write_text(
        json.dumps(ozetler, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for ozet in ozetler:
        print(
            f"{ozet['split']}: {ozet['toplam']} parca "
            f"({ozet['pozitif_parca']} yirtikli, {ozet['negatif_parca']} normal)"
        )


if __name__ == "__main__":
    main()
