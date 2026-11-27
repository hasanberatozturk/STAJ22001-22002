"""Buyuk kamera goruntusunde ortusen parcalarla yirtik taramasi yapar."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PROJE = Path(__file__).resolve().parent
VARSAYILAN_MODEL = (
    PROJE / "egitim_sonuclari" / "yirtik_pilot_v3_final" / "weights" / "best.pt"
)
os.environ.setdefault("YOLO_CONFIG_DIR", str(PROJE / ".ultralytics"))


def eksen_baslangiclari(uzunluk: int, parca: int, adim: int) -> list[int]:
    if uzunluk <= parca:
        return [0]
    degerler = list(range(0, uzunluk - parca + 1, adim))
    son = uzunluk - parca
    if degerler[-1] != son:
        degerler.append(son)
    return degerler


def iou(a: list[float], b: list[float]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    kesisim = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    alan_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    alan_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    birlesim = alan_a + alan_b - kesisim
    return kesisim / birlesim if birlesim else 0.0


def nms(kutular: list[dict], esik: float = 0.35) -> list[dict]:
    kalan = sorted(kutular, key=lambda oge: oge["guven"], reverse=True)
    secilen: list[dict] = []
    while kalan:
        en_iyi = kalan.pop(0)
        secilen.append(en_iyi)
        kalan = [oge for oge in kalan if iou(en_iyi["kutu"], oge["kutu"]) < esik]
    return secilen


def bir_goruntuyu_tara(model, yol: Path, guven: float, parca: int, adim: int):
    goruntu = Image.open(yol).convert("RGB")
    genislik, yukseklik = goruntu.size
    kutular: list[dict] = []

    for ust in eksen_baslangiclari(yukseklik, parca, adim):
        for sol in eksen_baslangiclari(genislik, parca, adim):
            kirpim = goruntu.crop((sol, ust, sol + parca, ust + parca))
            sonuc = model.predict(
                source=kirpim,
                conf=guven,
                imgsz=640,
                verbose=False,
            )[0]
            for xyxy, skor in zip(
                sonuc.boxes.xyxy.cpu().tolist(), sonuc.boxes.conf.cpu().tolist()
            ):
                kutular.append(
                    {
                        "kutu": [
                            xyxy[0] + sol,
                            xyxy[1] + ust,
                            xyxy[2] + sol,
                            xyxy[3] + ust,
                        ],
                        "guven": float(skor),
                    }
                )

    return goruntu, nms(kutular)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("kaynak", help="JPG dosyasi veya alt klasorleri olan kok dizin")
    parser.add_argument("--model", default=str(VARSAYILAN_MODEL))
    # Ek gerçek yırtık doğrulamasında 0,50; kenardaki kat/ipi eleyip
    # beş gerçek deliğin tamamını koruyan en düşük güvenli eşik oldu.
    parser.add_argument("--guven", type=float, default=0.50)
    parser.add_argument("--parca", type=int, default=768)
    parser.add_argument("--adim", type=int, default=512)
    args = parser.parse_args()

    from ultralytics import YOLO

    kaynak = Path(args.kaynak)
    yollar = [kaynak] if kaynak.is_file() else sorted(kaynak.rglob("*.jpg"))
    cikti = PROJE / "tahmin_sonuclari" / "taramali_final"
    cikti.mkdir(parents=True, exist_ok=True)
    model = YOLO(args.model)

    for yol in yollar:
        goruntu, kutular = bir_goruntuyu_tara(
            model, yol, args.guven, args.parca, args.adim
        )
        cizim = ImageDraw.Draw(goruntu)
        for oge in kutular:
            x1, y1, x2, y2 = oge["kutu"]
            cizim.rectangle((x1, y1, x2, y2), outline="lime", width=6)
            cizim.text((x1, max(0, y1 - 24)), f"yirtik {oge['guven']:.2f}", fill="lime")
        hedef = cikti / f"{yol.parent.parent.name}_{yol.parent.name}_{yol.name}"
        goruntu.save(hedef, quality=95)
        guvenler = ", ".join(f"%{oge['guven'] * 100:.1f}" for oge in kutular) or "yok"
        print(f"{yol.parent.parent.name}/{yol.parent.name}: {len(kutular)} kutu; {guvenler}")

    print("Isaretli sonuclar:", cikti)


if __name__ == "__main__":
    main()
