"""Arayüzde kullanılan iki fotoğraflı lazer yöntemini kontrol eder."""

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.laser_detection import lazer_fotograflarini_karsilastir


def dogrula(condition: bool, error_message: str) -> None:
    """Sonuç yanlışsa testi anlaşılır bir mesajla durdurur."""
    if not condition:
        raise RuntimeError(error_message)


def lazer_kapali_fotograf() -> np.ndarray:
    """Lazer kapalıyken görülen düz ve koyu bir örnek hazırlar."""
    return np.full((240, 360, 3), 45, dtype=np.uint8)


def lazer_acik_fotograf(
    bump_height: float = 0.0,
    line_width: int = 2,
) -> np.ndarray:
    """Gerçek kameraya gerek kalmadan yapay bir lazer çizgisi hazırlar."""
    frame = lazer_kapali_fotograf()
    height, width = frame.shape[:2]
    for x in range(25, width - 25):
        rise = bump_height * np.exp(-((x - width / 2) / 30.0) ** 2)
        y = int(105 + 0.05 * x - rise)
        cv2.circle(frame, (x, y), line_width, (45, 45, 255), -1)
    return frame


def normal_ve_kabarik_kontrolu() -> None:
    """Düz çizgiyle bükülmüş çizginin ayrıldığını kontrol eder."""
    off_frame = lazer_kapali_fotograf()
    normal = lazer_fotograflarini_karsilastir(
        off_frame,
        lazer_acik_fotograf(),
    )
    bump_result = lazer_fotograflarini_karsilastir(
        off_frame,
        lazer_acik_fotograf(14.0),
    )

    dogrula(not normal.has_bump, "Düz lazer çizgisi kabarık sayıldı")
    dogrula(bump_result.has_bump, "Kabarık lazer çizgisi bulunamadı")


def parlak_ve_dikey_lazer_kontrolu() -> None:
    """Kalın ve dikey görünen lazer çizgisini kontrol eder."""
    off_frame = lazer_kapali_fotograf()
    bright_normal = lazer_fotograflarini_karsilastir(
        off_frame,
        lazer_acik_fotograf(line_width=7),
    )
    dogrula(
        not bright_normal.has_bump,
        "Parlak düz lazer çizgisi kabarık sayıldı",
    )

    portrait_off = cv2.rotate(off_frame, cv2.ROTATE_90_CLOCKWISE)
    portrait_on = cv2.rotate(
        lazer_acik_fotograf(14.0),
        cv2.ROTATE_90_CLOCKWISE,
    )
    portrait_result = lazer_fotograflarini_karsilastir(portrait_off, portrait_on)
    dogrula(portrait_result.direction == "dikey", "Dikey lazer yönü bulunamadı")
    dogrula(portrait_result.has_bump, "Dikey lazerde kabarıklık bulunamadı")


def kisa_bosluk_kontrolu() -> None:
    """Çizgideki küçük gölge boşluklarının sonucu bozmadığını kontrol eder."""
    off_frame = lazer_kapali_fotograf()
    on_frame = lazer_acik_fotograf(14.0)
    for start in (90, 180, 270):
        on_frame[:, start:start + 8] = 45

    result = lazer_fotograflarini_karsilastir(off_frame, on_frame)
    dogrula(result.has_bump, "Boşluklu lazer çizgisi okunamadı")


def kavisli_lazer_fotografi(
    bump_height: float = 0.0,
    curve: float = 0.0,
    shift: float = 0.0,
    white_center: bool = False,
) -> np.ndarray:
    """Kavisli kumaş veya beyaza dönen lazer için yapay fotoğraf hazırlar."""
    frame = lazer_kapali_fotograf()
    height, width = frame.shape[:2]
    rows = np.arange(height, dtype=np.float32)[:, None]
    x = np.arange(width, dtype=np.float32)
    u = (x - width / 2) / (width / 2)
    line = (
        105 + 0.05 * x + shift + curve * (u**2 - 0.33)
        - bump_height * np.exp(-((x - width / 2) / 30.0) ** 2)
    )
    profile = np.exp(-0.5 * ((rows - line[None, :]) / 3.0) ** 2)
    profile[:, :25] = 0
    profile[:, width - 25:] = 0
    image = frame.astype(np.float32)
    image[:, :, 2] += 210 * profile
    if white_center:
        # Lazerin ortası tavana vurur ve kamera onu beyaz görür.
        image[profile > 0.5] = 255
    return np.clip(image, 0, 255).astype(np.uint8)


def beyaz_lazer_kontrolu() -> None:
    """Ortası beyaza dönen düz lazerin sahte sapma üretmediğini kontrol eder."""
    result = lazer_fotograflarini_karsilastir(
        lazer_kapali_fotograf(),
        kavisli_lazer_fotografi(white_center=True),
    )
    dogrula(not result.has_bump, "Ortası beyaz düz lazer kabarık sayıldı")
    dogrula(result.deviation < 2.0, "Ortası beyaz lazerde sapma çok yüksek")


def duz_referans_kontrolu() -> None:
    """Kavisli düz kumaşın referansla temizlendiğini ve tümseğin kaldığını kontrol eder."""
    off_frame = lazer_kapali_fotograf()
    # Kavis sabit sınırı aşacak kadar büyük: referanssız ölçüm yanlış alarm verir.
    curved = lazer_fotograflarini_karsilastir(
        off_frame, kavisli_lazer_fotografi(curve=14.0)
    )
    dogrula(curved.has_bump, "Deney kavisi sabit sınırı aşmıyor")
    dogrula(curved.profile is not None, "Lazer profili kaydedilmedi")
    reference = curved.profile

    flat_again = lazer_fotograflarini_karsilastir(
        off_frame, kavisli_lazer_fotografi(curve=14.0, shift=3.0), reference
    )
    dogrula(flat_again.reference_used, "Referans kullanılmadı")
    dogrula(not flat_again.has_bump, "Referanslı düz kumaş kabarık sayıldı")

    bump = lazer_fotograflarini_karsilastir(
        off_frame, kavisli_lazer_fotografi(bump_height=8.0, curve=14.0), reference
    )
    dogrula(bump.reference_used and bump.has_bump, "Referanslı tümsek bulunamadı")

    rotated = lazer_fotograflarini_karsilastir(
        cv2.rotate(off_frame, cv2.ROTATE_90_CLOCKWISE),
        cv2.rotate(kavisli_lazer_fotografi(curve=14.0), cv2.ROTATE_90_CLOCKWISE),
        reference,
    )
    dogrula(not rotated.reference_used, "Farklı yöndeki referans kullanıldı")


def hatali_fotograf_kontrolu() -> None:
    """Lazer olmayan veya boyutu farklı fotoğrafların kabul edilmediğini kontrol eder."""
    off_frame = lazer_kapali_fotograf()
    invalid_pairs = (
        (off_frame, off_frame.copy()),
        (off_frame, np.full((200, 300, 3), 45, dtype=np.uint8)),
    )

    for first, second in invalid_pairs:
        try:
            lazer_fotograflarini_karsilastir(first, second)
        except ValueError:
            continue
        raise RuntimeError("Hatalı lazer fotoğrafları kabul edildi")


def ana_test() -> None:
    normal_ve_kabarik_kontrolu()
    parlak_ve_dikey_lazer_kontrolu()
    kisa_bosluk_kontrolu()
    beyaz_lazer_kontrolu()
    duz_referans_kontrolu()
    hatali_fotograf_kontrolu()
    print("Lazer kontrolleri geçti.")


if __name__ == "__main__":
    ana_test()
