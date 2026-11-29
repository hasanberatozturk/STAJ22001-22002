"""Yirtik modelini parca veri setinde yeniden egitir."""

from pathlib import Path
import shutil

from ultralytics import YOLO


KOK = Path(__file__).resolve().parent
VERI = KOK / "yirtik_parca_dataset.yaml"
BASLANGIC_ADAYLARI = [
    KOK / "secilen_modeller" / "yirtik_best_nihai.pt",
    KOK / "yolo11n.pt",
]
CIKTI = KOK / "secilen_modeller" / "yirtik_best_parcali.pt"


def main():
    baslangic = next((p for p in BASLANGIC_ADAYLARI if p.exists()), None)
    if baslangic is None:
        raise FileNotFoundError("Baslangic yirtik modeli bulunamadi.")
    if not VERI.exists():
        raise FileNotFoundError("Once yirtik_parca_verisini_hazirla.py calistirilmali.")

    model = YOLO(str(baslangic))
    sonuc = model.train(
        data=str(VERI),
        epochs=55,
        imgsz=640,
        batch=4,
        device="cpu",
        workers=0,
        patience=15,
        seed=42,
        deterministic=True,
        optimizer="AdamW",
        lr0=0.001,
        lrf=0.05,
        weight_decay=0.0005,
        close_mosaic=10,
        mosaic=0.05,
        mixup=0.0,
        degrees=2.0,
        translate=0.04,
        scale=0.10,
        fliplr=0.5,
        project=str(KOK / "runs"),
        name="yirtik_parcali_v2",
        exist_ok=True,
        verbose=True,
    )
    best = Path(sonuc.save_dir) / "weights" / "best.pt"
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, CIKTI)
    print(f"MODEL HAZIR: {CIKTI}")


if __name__ == "__main__":
    main()
