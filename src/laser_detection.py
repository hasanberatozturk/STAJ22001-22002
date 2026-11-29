"""Lazer kapalı ve açık iki fotoğraftan kabarıklık sonucunu bulur."""

from dataclasses import dataclass

import cv2
import numpy as np

from .config import (
    LASER_BUMP_THRESHOLD,
    LASER_IMAGE_WIDTH,
    LASER_MIN_LENGTH_RATIO,
    LASER_REFERENCE_MIN_OVERLAP,
    LASER_REFERENCE_THRESHOLD,
    LASER_SATURATION_LEVEL,
    LASER_X_RANGE,
    LASER_Y_RANGE,
)


@dataclass(frozen=True, eq=False)
class LazerProfili:
    """Lazer çizgisinin her sütundaki yüksekliğini orijinal piksel olarak tutar."""

    direction: str
    frame_shape: tuple[int, int]
    x: np.ndarray
    y: np.ndarray


@dataclass(frozen=True)
class LazerOlcumu:
    """Bulunan lazer çizgisinin ölçüm bilgilerini tutar."""

    deviation: float
    signal: float
    length_ratio: float = 0.0
    profile: LazerProfili | None = None


@dataclass(frozen=True)
class LazerKarsilastirma:
    """İki fotoğraf karşılaştırıldıktan sonra arayüze gönderilen sonuçtur."""

    has_bump: bool
    deviation: float
    signal: float
    length_ratio: float
    threshold: float
    direction: str
    # Düz kumaş referansı kullanıldıysa kavis ve lens bükülmesi sonuçtan çıkarılmıştır.
    reference_used: bool = False
    # Bu ölçüm daha sonra "düz referans" olarak kaydedilebilsin diye profil saklanır.
    profile: LazerProfili | None = None


def _cizgi_sapmasi(
    x_values: np.ndarray,
    y_values: np.ndarray,
    min_tolerance: float,
) -> float:
    """Lazerin normal eğimini çıkarıp kalan bükülmeyi hesaplar."""
    if len(x_values) < 2:
        raise ValueError("Lazer profili ölçüm için çok kısa.")

    # Lazer kamerada biraz eğik durabilir. Bu eğim kabarıklık olmadığı için çıkarılıyor.
    valid_points = np.ones_like(x_values, dtype=bool)
    for _ in range(2):
        line_factors = np.polyfit(
            x_values[valid_points],
            y_values[valid_points],
            1,
        )
        differences = y_values - np.polyval(line_factors, x_values)
        middle = float(np.median(differences[valid_points]))
        spread = float(np.median(np.abs(differences[valid_points] - middle)))
        tolerance = max(min_tolerance, 4.0 * 1.4826 * spread)
        new_points = np.abs(differences - middle) <= tolerance
        if int(np.sum(new_points)) < 2:
            break
        valid_points = new_points

    line_factors = np.polyfit(
        x_values[valid_points],
        y_values[valid_points],
        1,
    )
    differences = y_values - np.polyval(line_factors, x_values)
    return float(np.percentile(differences, 98) - np.percentile(differences, 2))


def _medyan_filtresi(values: np.ndarray, size: int) -> np.ndarray:
    """Çizgideki küçük kamera titreşimlerini azaltır."""
    edge = size // 2
    padded = np.pad(values, (edge, edge), mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded, size)
    return np.median(windows, axis=1)


def _doygun_lazeri_doldur(
    red_score: np.ndarray,
    off_frame: np.ndarray,
    on_frame: np.ndarray,
) -> np.ndarray:
    """Ortası beyaza dönen lazer çizgisini kırmızı skora geri ekler."""
    # Lazer çok parlaksa açık karede kırmızının yanında yeşil ve mavi de tavana
    # vurur. Bu piksellerde kırmızı skor sıfıra düşer ve çizginin ortası boş kalır.
    # Kod da çizginin alt ya da üst kenarına atlar. Kırmızısı tavana vuran ve
    # parlaklığı artan pikselleri parlaklık artışıyla doldurup çizgiyi bütün yapıyorum.
    saturated = on_frame[:, :, 2] >= LASER_SATURATION_LEVEL
    if not np.any(saturated):
        return red_score
    brightness_gain = np.mean(on_frame - off_frame, axis=2)
    filled = np.where(
        saturated & (brightness_gain > 0.0),
        np.maximum(red_score, brightness_gain),
        red_score,
    )
    return filled.astype(np.float32)


def _referansa_gore_sapma(
    profile: LazerProfili,
    reference: LazerProfili,
) -> float | None:
    """Ölçülen çizgiden düz kumaşın çizgisini çıkarıp kalan bükülmeyi bulur."""
    if (
        reference.direction != profile.direction
        or reference.frame_shape != profile.frame_shape
    ):
        return None
    start = max(float(profile.x[0]), float(reference.x[0]))
    end = min(float(profile.x[-1]), float(reference.x[-1]))
    common = (profile.x >= start) & (profile.x <= end)
    if np.sum(common) < LASER_REFERENCE_MIN_OVERLAP * len(profile.x):
        return None

    # Kumaş kalınlığı çizgiyi bütün olarak kaydırabilir. Bu kayma ve eğim
    # _cizgi_sapmasi içindeki doğru uydurma ile çıkarılır; geriye yalnız yerel
    # yükselme kalır.
    x = profile.x[common]
    difference = profile.y[common] - np.interp(x, reference.x, reference.y)
    return _cizgi_sapmasi(x, difference, min_tolerance=2.0)


def lazer_fotograflarini_karsilastir(
    laser_off_frame: np.ndarray,
    laser_on_frame: np.ndarray,
    reference: LazerProfili | None = None,
) -> LazerKarsilastirma:
    """Lazer kapalı ve açık fotoğrafı karşılaştırıp sonucu döndürür.

    reference verilirse aynı düzenekte alınmış düz kumaş çizgisi sonuçtan çıkarılır.
    """
    if laser_off_frame is None or laser_on_frame is None:
        raise ValueError("Karşılaştırma için iki fotoğraf da gereklidir.")
    if laser_off_frame.shape != laser_on_frame.shape:
        raise ValueError("İki fotoğrafın görüntü boyutu aynı değil.")

    # İki kare arasındaki kırmızı artış lazer çizgisini ortaya çıkarıyor.
    off_frame = laser_off_frame.astype(np.float32)
    on_frame = laser_on_frame.astype(np.float32)
    color_diff = on_frame - off_frame
    red_score = (
        color_diff[:, :, 2]
        - 0.55 * color_diff[:, :, 1]
        - 0.45 * color_diff[:, :, 0]
    )
    red_score = np.clip(red_score, 0.0, None)
    red_score = _doygun_lazeri_doldur(red_score, off_frame, on_frame)

    # Telefon yatay veya dik tutulabildiği için iki yön de deneniyor.
    candidates: list[tuple[float, str, LazerOlcumu]] = []
    for direction, score in (
        ("yatay", red_score),
        ("dikey", cv2.rotate(red_score, cv2.ROTATE_90_CLOCKWISE)),
    ):
        try:
            measurement, quality = _fark_goruntusunden_lazer_olc(score, direction)
            candidates.append((quality, direction, measurement))
        except ValueError:
            continue

    if not candidates:
        raise ValueError(
            "Lazer çizgisi okunamadı. Kamerayı sabit tutup lazeri açtıktan sonra "
            "bir saniye bekleyerek fotoğrafı tekrar alın."
        )

    # Referans varsa onunla aynı yöndeki çizgi tercih edilir.
    if reference is not None:
        same_direction = [
            candidate for candidate in candidates if candidate[1] == reference.direction
        ]
        candidates = same_direction or candidates

    _, laser_direction, measurement = max(candidates, key=lambda candidate: candidate[0])
    deviation = measurement.deviation
    threshold = LASER_BUMP_THRESHOLD
    reference_used = False
    if reference is not None and measurement.profile is not None:
        reference_deviation = _referansa_gore_sapma(measurement.profile, reference)
        if reference_deviation is not None:
            deviation = reference_deviation
            threshold = LASER_REFERENCE_THRESHOLD
            reference_used = True

    return LazerKarsilastirma(
        has_bump=deviation >= threshold,
        deviation=deviation,
        signal=measurement.signal,
        length_ratio=measurement.length_ratio,
        threshold=threshold,
        direction=laser_direction,
        reference_used=reference_used,
        profile=measurement.profile,
    )


def _lazer_alanini_hazirla(
    red_score: np.ndarray,
) -> tuple[np.ndarray, float, tuple[int, int]]:
    """Ölçüm görüntüsünü küçültür; inceleme alanını, ölçeği ve alan başlangıcını döndürür."""
    original_height, original_width = red_score.shape
    if original_width > LASER_IMAGE_WIDTH:
        work_width = LASER_IMAGE_WIDTH
        work_height = round(
            original_height * work_width / original_width
        )
        red_score = cv2.resize(
            red_score,
            (work_width, work_height),
            interpolation=cv2.INTER_AREA,
        )

    height_scale = original_height / red_score.shape[0]
    height, width = red_score.shape
    x0 = int(width * LASER_X_RANGE[0])
    x1 = int(width * LASER_X_RANGE[1])
    y0 = int(height * LASER_Y_RANGE[0])
    y1 = int(height * LASER_Y_RANGE[1])
    area = red_score[y0:y1, x0:x1]
    if area.shape[0] < 20 or area.shape[1] < 40:
        raise ValueError("Lazer için bakılan görüntü alanı çok küçük.")

    return area, height_scale, (x0, y0)


def _cizgi_merkezlerini_bul(
    smoothed: np.ndarray,
    peak_rows: np.ndarray,
    baseline: np.ndarray,
    valid_columns: np.ndarray,
) -> np.ndarray:
    """Kalın lazer çizgisinin her sütundaki ağırlıklı merkezini bulur."""
    # Lazer kalın görünse bile çizginin ortasını bulmak için ağırlıklı ortalama alınıyor.
    centers = np.full(smoothed.shape[1], np.nan, dtype=np.float64)
    window = max(5, round(smoothed.shape[0] * 0.025))
    for column in valid_columns:
        peak = int(peak_rows[column])
        bottom = max(0, peak - window)
        top = min(smoothed.shape[0], peak + window + 1)
        values = smoothed[bottom:top, column]
        weights = np.clip(values - baseline[column], 0.0, None)
        if float(np.sum(weights)) > 1e-6:
            rows = np.arange(bottom, top, dtype=np.float64)
            centers[column] = float(np.average(rows, weights=weights))

    return centers


def _fark_goruntusunden_lazer_olc(
    red_score: np.ndarray,
    direction: str = "yatay",
) -> tuple[LazerOlcumu, float]:
    """Kırmızı fark görüntüsünden lazer çizgisinin orta noktalarını çıkarır."""
    area, height_scale, (x0, y0) = _lazer_alanini_hazirla(red_score)

    # Her sütundaki en güçlü kırmızı bölge lazer için aday kabul ediliyor.
    smoothed = cv2.GaussianBlur(area, (1, 5), 0)
    peak_rows = np.argmax(smoothed, axis=0)
    baseline = np.percentile(smoothed, 65, axis=0)
    peak_strength = np.max(smoothed, axis=0) - baseline

    strong_value = float(np.percentile(peak_strength, 80))
    signal_threshold = max(8.0, min(35.0, strong_value * 0.25))
    valid = peak_strength >= signal_threshold
    valid_columns = np.flatnonzero(valid)
    if len(valid_columns) < 40:
        raise ValueError("Lazer sinyali yeterince güçlü değil.")

    first_column = int(valid_columns[0])
    last_column = int(valid_columns[-1])
    length_ratio = (last_column - first_column + 1) / area.shape[1]
    fill_ratio = len(valid_columns) / max(1, last_column - first_column + 1)
    if length_ratio < LASER_MIN_LENGTH_RATIO or fill_ratio < 0.30:
        raise ValueError("Uzun bir lazer çizgisi bulunamadı.")

    centers = _cizgi_merkezlerini_bul(
        smoothed, peak_rows, baseline, valid_columns
    )

    used = np.flatnonzero(np.isfinite(centers))
    if len(used) < 40:
        raise ValueError("Lazer çizgisinin merkezi hesaplanamadı.")

    # Kısa boşluklar tamamlanıyor ve küçük titreşimler temizleniyor.
    x = np.arange(used[0], used[-1] + 1, dtype=np.float64)
    y = np.interp(x, used, centers[used])
    filter_size = min(11, len(y) if len(y) % 2 else len(y) - 1)
    if filter_size >= 3:
        y = _medyan_filtresi(y, filter_size)

    deviation = _cizgi_sapmasi(x, y, min_tolerance=2.0) * height_scale
    signal = float(np.median(peak_strength[valid]))
    # Kalite puanı yalnız yatay ve dikey adaylardan daha iyi olanı seçmek için kullanılıyor.
    quality = length_ratio * fill_ratio * max(signal, 1.0)
    # Çizgi, referansla karşılaştırılabilsin diye orijinal görüntü pikseline çevrilir.
    profile = LazerProfili(
        direction=direction,
        frame_shape=(int(red_score.shape[0]), int(red_score.shape[1])),
        x=(x + x0) * height_scale,
        y=(y + y0) * height_scale,
    )
    return (
        LazerOlcumu(
            deviation=deviation,
            signal=signal,
            length_ratio=float(length_ratio),
            profile=profile,
        ),
        float(quality),
    )
