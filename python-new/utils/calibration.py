"""
Kamera kalibrasyon modülü.
X-Rite ColorChecker ile polinom düzeltme matrisi hesaplama.
Kalibrasyon profili oluşturma ve uygulama.
"""

import json
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

CALIBRATION_PATH = Path(__file__).parent.parent / "data" / "calibration.json"

# X-Rite ColorChecker Classic referans sRGB değerleri (D50 adaptasyonlu)
# 24 yama, her biri [R, G, B] (0-255)
COLORCHECKER_REFERENCE_RGB = np.array([
    [115, 82, 68],    # 1. Dark Skin
    [194, 150, 130],  # 2. Light Skin
    [98, 122, 157],   # 3. Blue Sky
    [87, 108, 67],    # 4. Foliage
    [133, 128, 177],  # 5. Blue Flower
    [103, 189, 170],  # 6. Bluish Green
    [214, 126, 44],   # 7. Orange
    [80, 91, 166],    # 8. Purplish Blue
    [193, 90, 99],    # 9. Moderate Red
    [94, 60, 108],    # 10. Purple
    [157, 188, 64],   # 11. Yellow Green
    [224, 163, 46],   # 12. Orange Yellow
    [56, 61, 150],    # 13. Blue
    [70, 148, 73],    # 14. Green
    [175, 54, 60],    # 15. Red
    [231, 199, 31],   # 16. Yellow
    [187, 86, 149],   # 17. Magenta
    [8, 133, 161],    # 18. Cyan
    [243, 243, 242],  # 19. White
    [200, 200, 200],  # 20. Neutral 8
    [160, 160, 160],  # 21. Neutral 6.5
    [122, 122, 121],  # 22. Neutral 5
    [85, 85, 85],     # 23. Neutral 3.5
    [52, 52, 52],     # 24. Black
], dtype=np.float64)


def detect_patches_manual(image: Image.Image, patch_coords: list[tuple]) -> np.ndarray:
    """
    Manuel yama koordinatlarından ortalama RGB değerlerini çıkar.

    Args:
        image: ColorChecker fotoğrafı
        patch_coords: [(x, y, w, h), ...] 24 yama koordinatı

    Returns:
        np.ndarray (24, 3) — ortalama RGB (0-255)
    """
    arr = np.asarray(image.convert("RGB"), dtype=np.float64)
    patches = []

    for x, y, w, h in patch_coords:
        patch = arr[y:y + h, x:x + w]
        avg_rgb = patch.reshape(-1, 3).mean(axis=0)
        patches.append(avg_rgb)

    return np.array(patches)


def compute_correction_matrix(
    measured_rgb: np.ndarray,
    reference_rgb: np.ndarray = None,
    degree: int = 2,
) -> dict:
    """
    Polinom düzeltme matrisi hesapla.

    Kamera RGB'sini gerçek sRGB'ye dönüştürmek için
    en küçük kareler polinom regresyon uygula.

    Args:
        measured_rgb: (N, 3) kameradan ölçülen RGB değerleri (0-255)
        reference_rgb: (N, 3) referans sRGB değerleri (default: ColorChecker)
        degree: polinom derecesi (1=lineer, 2=kuadratik, 3=kübik)

    Returns:
        Kalibrasyon profili dict
    """
    if reference_rgb is None:
        reference_rgb = COLORCHECKER_REFERENCE_RGB

    measured = measured_rgb / 255.0
    reference = reference_rgb / 255.0

    # Polinom özellik matrisi oluştur
    features = _build_polynomial_features(measured, degree)

    # Her kanal için ayrı regresyon
    coefficients = {}
    residuals = {}
    for ch, ch_name in enumerate(["R", "G", "B"]):
        target = reference[:, ch]
        # Least squares çözüm
        result = np.linalg.lstsq(features, target, rcond=None)
        coefficients[ch_name] = result[0].tolist()
        if result[1].size > 0:
            residuals[ch_name] = float(result[1][0])
        else:
            predicted = features @ result[0]
            residuals[ch_name] = float(np.mean((predicted - target) ** 2))

    # Ortalama hata hesapla
    avg_error = np.mean(list(residuals.values()))

    profile = {
        "degree": degree,
        "n_patches": len(measured_rgb),
        "coefficients": coefficients,
        "residuals": residuals,
        "avg_mse": avg_error,
    }

    return profile


def _build_polynomial_features(rgb: np.ndarray, degree: int) -> np.ndarray:
    """RGB değerlerinden polinom özellik matrisi oluştur."""
    R, G, B = rgb[:, 0], rgb[:, 1], rgb[:, 2]

    if degree == 1:
        # Lineer: [1, R, G, B]
        features = np.column_stack([np.ones(len(R)), R, G, B])
    elif degree == 2:
        # Kuadratik: [1, R, G, B, R², G², B², RG, RB, GB]
        features = np.column_stack([
            np.ones(len(R)), R, G, B,
            R**2, G**2, B**2,
            R * G, R * B, G * B,
        ])
    else:
        # Kübik: yukarıdakiler + 3. derece terimler
        features = np.column_stack([
            np.ones(len(R)), R, G, B,
            R**2, G**2, B**2,
            R * G, R * B, G * B,
            R**3, G**3, B**3,
            R**2 * G, R**2 * B, G**2 * R, G**2 * B, B**2 * R, B**2 * G,
            R * G * B,
        ])

    return features


def save_calibration(profile: dict):
    """Kalibrasyon profilini dosyaya kaydet."""
    CALIBRATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CALIBRATION_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)


def load_calibration() -> Optional[dict]:
    """Kalibrasyon profilini yükle."""
    if not CALIBRATION_PATH.exists():
        return None
    with open(CALIBRATION_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def apply_correction(rgb: np.ndarray, profile: dict) -> np.ndarray:
    """
    Kalibrasyon profilini RGB değerine uygula.

    Args:
        rgb: (3,) veya (N, 3) — RGB değerleri (0-1)
        profile: Kalibrasyon profili dict

    Returns:
        Düzeltilmiş RGB (0-1)
    """
    single = rgb.ndim == 1
    if single:
        rgb = rgb.reshape(1, 3)

    degree = profile["degree"]
    features = _build_polynomial_features(rgb, degree)

    corrected = np.zeros_like(rgb)
    for ch, ch_name in enumerate(["R", "G", "B"]):
        coeffs = np.array(profile["coefficients"][ch_name])
        corrected[:, ch] = features @ coeffs

    # 0-1 aralığında tut
    corrected = np.clip(corrected, 0.0, 1.0)

    if single:
        return corrected[0]
    return corrected
