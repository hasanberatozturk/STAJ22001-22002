"""Leke ve yirtik modellerini ayni goruntu uzerinde birlikte calistirir.

Sonuc siniflari: NORMAL, LEKE, YIRTIK veya LEKE+YIRTIK.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
from ultralytics import YOLO


RESIM_UZANTILARI = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VARSAYILAN_LEKE_ESIGI = 0.58
VARSAYILAN_YIRTIK_ESIGI = 0.61


def kok_klasoru() -> Path:
    return Path(__file__).resolve().parent


def esikleri_oku(kok: Path) -> tuple[float, float]:
    rapor_yolu = kok / "nihai_degerlendirme.json"
    if not rapor_yolu.exists():
        return VARSAYILAN_LEKE_ESIGI, VARSAYILAN_YIRTIK_ESIGI

    rapor = json.loads(rapor_yolu.read_text(encoding="utf-8"))
    return (
        float(rapor["leke"]["karar_esigi"]),
        float(rapor["yirtik"]["karar_esigi"]),
    )


def resimleri_bul(kaynak: Path) -> list[Path]:
    if kaynak.is_file() and kaynak.suffix.lower() in RESIM_UZANTILARI:
        return [kaynak]
    if kaynak.is_dir():
        return sorted(
            yol for yol in kaynak.rglob("*")
            if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI
        )
    raise FileNotFoundError(f"Gecerli resim veya klasor bulunamadi: {kaynak}")


def leke_skoru(model: YOLO, resim: Path) -> float:
    sonuc = model.predict(source=str(resim), imgsz=640, verbose=False)[0]
    leke_indeksi = next(
        int(indeks) for indeks, ad in sonuc.names.items() if ad == "leke"
    )
    return float(sonuc.probs.data[leke_indeksi].item())


def yirtik_sonucu(model: YOLO, resim: Path) -> tuple[float, list[list[float]]]:
    sonuc = model.predict(source=str(resim), conf=0.001, imgsz=640, verbose=False)[0]
    if len(sonuc.boxes) == 0:
        return 0.0, []

    skorlar = sonuc.boxes.conf.cpu().tolist()
    kutular = sonuc.boxes.xyxy.cpu().tolist()
    en_yuksek = max(skorlar)
    return float(en_yuksek), [
        kutu for kutu, skor in zip(kutular, skorlar)
        if float(skor) >= VARSAYILAN_YIRTIK_ESIGI
    ]


def karar_ver(leke_var: bool, yirtik_var: bool) -> str:
    if leke_var and yirtik_var:
        return "LEKE+YIRTIK"
    if leke_var:
        return "LEKE"
    if yirtik_var:
        return "YIRTIK"
    return "NORMAL"


def goruntu_kaydet(
    kaynak: Path,
    hedef: Path,
    karar: str,
    leke_skor: float,
    yirtik_skor: float,
    kutular: list[list[float]],
) -> None:
    goruntu = cv2.imread(str(kaynak))
    if goruntu is None:
        return

    renk = (0, 180, 0) if karar == "NORMAL" else (0, 0, 230)
    for x1, y1, x2, y2 in kutular:
        cv2.rectangle(
            goruntu,
            (int(x1), int(y1)),
            (int(x2), int(y2)),
            (0, 0, 255),
            3,
        )

    yazi = f"{karar} | leke %{leke_skor * 100:.1f} | yirtik %{yirtik_skor * 100:.1f}"
    cv2.rectangle(goruntu, (0, 0), (min(goruntu.shape[1], 900), 55), (0, 0, 0), -1)
    cv2.putText(
        goruntu,
        yazi,
        (12, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        renk,
        2,
        cv2.LINE_AA,
    )
    hedef.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(hedef), goruntu)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bir resim veya klasorde leke ve yirtik kabul tahmini yapar."
    )
    parser.add_argument("kaynak", type=Path, help="Resim ya da resim klasoru")
    parser.add_argument("--cikti", type=Path, default=Path("nihai_tahmin_sonuclari"))
    parser.add_argument("--leke-esigi", type=float, default=None)
    parser.add_argument("--yirtik-esigi", type=float, default=None)
    args = parser.parse_args()

    kok = kok_klasoru()
    rapor_leke_esigi, rapor_yirtik_esigi = esikleri_oku(kok)
    leke_esigi = args.leke_esigi if args.leke_esigi is not None else rapor_leke_esigi
    yirtik_esigi = (
        args.yirtik_esigi if args.yirtik_esigi is not None else rapor_yirtik_esigi
    )

    global VARSAYILAN_YIRTIK_ESIGI
    VARSAYILAN_YIRTIK_ESIGI = yirtik_esigi

    model_klasoru = kok / "secilen_modeller"
    leke_modeli = YOLO(model_klasoru / "leke_best_nihai.pt")
    yirtik_modeli = YOLO(model_klasoru / "yirtik_best_nihai.pt")
    resimler = resimleri_bul(args.kaynak)
    if not resimler:
        raise ValueError(f"Kaynakta desteklenen görüntü bulunamadı: {args.kaynak}")

    args.cikti.mkdir(parents=True, exist_ok=True)
    satirlar = []
    for sira, resim in enumerate(resimler, start=1):
        l_skor = leke_skoru(leke_modeli, resim)
        y_skor, kutular = yirtik_sonucu(yirtik_modeli, resim)
        leke_var = l_skor >= leke_esigi
        yirtik_var = y_skor >= yirtik_esigi
        karar = karar_ver(leke_var, yirtik_var)

        satir = {
            "resim": str(resim),
            "karar": karar,
            "leke_skoru": round(l_skor, 6),
            "yirtik_skoru": round(y_skor, 6),
            "leke_esigi": leke_esigi,
            "yirtik_esigi": yirtik_esigi,
        }
        satirlar.append(satir)
        goruntu_kaydet(
            resim,
            args.cikti / f"{sira:03d}_{resim.name}",
            karar,
            l_skor,
            y_skor,
            kutular,
        )
        print(
            f"{resim.name}: {karar} | "
            f"leke=%{l_skor * 100:.2f} | yirtik=%{y_skor * 100:.2f}"
        )

    with (args.cikti / "tahminler.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=list(satirlar[0]))
        yazici.writeheader()
        yazici.writerows(satirlar)

    print(f"\nToplam {len(satirlar)} resim islendi.")
    print(f"Sonuclar: {args.cikti.resolve()}")


if __name__ == "__main__":
    main()
