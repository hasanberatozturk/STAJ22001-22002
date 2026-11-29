"""Yirtik etiketlerini tek bir kontrol montajinda gosterir."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


KOK = Path(__file__).resolve().parent
VERI = KOK / "yirtik_dataset"


def ana() -> None:
    paneller = []
    for split in ("train", "val"):
        for resim_yolu in sorted((VERI / "images" / split).glob("*Y*.jpg")):
            etiket_yolu = VERI / "labels" / split / f"{resim_yolu.stem}.txt"
            satirlar = [s for s in etiket_yolu.read_text().splitlines() if s.strip()]
            if not satirlar:
                continue
            resim = cv2.imread(str(resim_yolu))
            h, w = resim.shape[:2]
            for satir in satirlar:
                _, cx, cy, bw, bh = map(float, satir.split())
                x1 = int((cx - bw / 2) * w)
                y1 = int((cy - bh / 2) * h)
                x2 = int((cx + bw / 2) * w)
                y2 = int((cy + bh / 2) * h)
                cv2.rectangle(resim, (x1, y1), (x2, y2), (0, 0, 255), 5)
            cv2.putText(resim, f"{split} | {resim_yolu.stem}", (30, 55),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 255, 255), 3)
            paneller.append(cv2.resize(resim, (640, 360)))

    satirlar = []
    for baslangic in range(0, len(paneller), 4):
        grup = paneller[baslangic:baslangic + 4]
        while len(grup) < 4:
            grup.append(np.zeros_like(paneller[0]))
        satirlar.append(np.hstack(grup))
    montaj = np.vstack(satirlar)
    hedef = KOK / "yirtik_kutu_onizleme.jpg"
    cv2.imwrite(str(hedef), montaj)
    print(hedef)


if __name__ == "__main__":
    ana()
