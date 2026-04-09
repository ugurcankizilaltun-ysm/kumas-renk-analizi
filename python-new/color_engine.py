"""
Renk bilimi motoru — colour-science kütüphanesi üzerinde çalışır.
CMC(2:1), CIEDE2000, CAM16-UCS, çoklu illuminant desteği.
Görüntü kalite istatistikleri ve özel preset yükleme.
"""

import json
import os
from pathlib import Path

import numpy as np
from colour import (
    XYZ_to_Lab,
    sRGB_to_XYZ,
    delta_E,
    XYZ_to_CAM16UCS,
)
from colour.difference import delta_E_CMC, delta_E_CAM16UCS
from colour.models import Lab_to_LCHab
from PIL import Image

# ──────────────────────────────────────────────
# Illuminant kromatiklik koordinatları (CIE 1964 10° observer)
# XYZ_to_Lab fonksiyonu xy kromatiklik koordinatları bekler.
# ──────────────────────────────────────────────
ILLUMINANT_WP = {
    "D65": np.array([0.31382, 0.33100]),
    "CWF": np.array([0.37925, 0.36733]),
    "F11": np.array([0.38541, 0.37123]),
    "A":   np.array([0.45117, 0.40594]),
}

ILLUMINANT_LABELS = {
    "D65": "D65 (Gün Işığı)",
    "CWF": "CWF (F02)",
    "F11": "F11 (TL84)",
    "A":   "A (Tungsten)",
}

# ──────────────────────────────────────────────
# Müşteri Presetleri
# ──────────────────────────────────────────────
CUSTOMERS = {
    "nike_labdip": {
        "name": "Nike — Lab Dip",
        "illuminants": ["D65", "CWF", "A"],
        "tol": {"DE": 0.70, "DL": 0.40, "DC": 0.40, "DH": 0.40},
        "secondary_de": {"CWF": 1.0, "A": 1.0},
    },
    "nike_prod": {
        "name": "Nike — Prodüksiyon",
        "illuminants": ["D65", "CWF", "A"],
        "tol": {"DE": 1.20, "DL": 0.97, "DC": 0.50, "DH": 0.50},
        "secondary_de": {"CWF": 1.5, "A": 1.5},
    },
    "lacoste": {
        "name": "Lacoste",
        "illuminants": ["D65", "F11"],
        "tol": {"DE": 1.0, "DL": 1.0, "DC": 1.0, "DH": 0.5},
        "secondary_de": {"F11": 1.0},
    },
    "custom": {
        "name": "Özel Tolerans",
        "illuminants": ["D65"],
        "tol": {"DE": 2.0, "DL": 1.0, "DC": 1.0, "DH": 1.0},
        "secondary_de": {},
    },
}

# ──────────────────────────────────────────────
# Özel Preset Yükleme
# ──────────────────────────────────────────────
CUSTOM_PRESETS_PATH = Path(__file__).parent / "data" / "custom_presets.json"


def load_custom_presets():
    """custom_presets.json varsa yükle ve CUSTOMERS'a ekle."""
    if CUSTOM_PRESETS_PATH.exists():
        with open(CUSTOM_PRESETS_PATH, "r", encoding="utf-8") as f:
            presets = json.load(f)
        for key, preset in presets.items():
            if key not in CUSTOMERS:
                CUSTOMERS[key] = preset


def save_custom_preset(key: str, preset: dict):
    """Yeni özel preset kaydet."""
    existing = {}
    if CUSTOM_PRESETS_PATH.exists():
        with open(CUSTOM_PRESETS_PATH, "r", encoding="utf-8") as f:
            existing = json.load(f)
    existing[key] = preset
    CUSTOM_PRESETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CUSTOM_PRESETS_PATH, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)
    CUSTOMERS[key] = preset


def delete_custom_preset(key: str):
    """Özel preseti sil (yerleşik presetler silinemez)."""
    builtin = {"nike_labdip", "nike_prod", "lacoste", "custom"}
    if key in builtin:
        return False
    if CUSTOM_PRESETS_PATH.exists():
        with open(CUSTOM_PRESETS_PATH, "r", encoding="utf-8") as f:
            existing = json.load(f)
        existing.pop(key, None)
        with open(CUSTOM_PRESETS_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
    CUSTOMERS.pop(key, None)
    return True


# Uygulama başlangıcında özel presetleri yükle
load_custom_presets()


# ──────────────────────────────────────────────
# Görüntüden ortalama renk çıkarma
# ──────────────────────────────────────────────
def image_to_avg_rgb(image: Image.Image) -> np.ndarray:
    """PIL Image → ortalama RGB (0-1 aralığında)."""
    arr = np.asarray(image.convert("RGB"), dtype=np.float64) / 255.0
    return arr.reshape(-1, 3).mean(axis=0)


def image_to_grid_avg_rgb(image: Image.Image, grid_size: int = 8) -> np.ndarray:
    """Görüntüyü grid_size x grid_size hücreye böl, her hücrenin ort. RGB'sini al."""
    arr = np.asarray(image.convert("RGB"), dtype=np.float64) / 255.0
    h, w, _ = arr.shape
    ch, cw = h // grid_size, w // grid_size
    cells = []
    for gy in range(grid_size):
        for gx in range(grid_size):
            cell = arr[gy * ch:(gy + 1) * ch, gx * cw:(gx + 1) * cw]
            cells.append(cell.reshape(-1, 3).mean(axis=0))
    return np.array(cells)


# ──────────────────────────────────────────────
# RGB → Lab dönüşümü (illuminant bazlı)
# ──────────────────────────────────────────────
def rgb_to_lab(rgb: np.ndarray, illuminant: str = "D65") -> np.ndarray:
    """sRGB (0-1) → CIELab. Belirtilen illuminant white point kullanır."""
    xyz = sRGB_to_XYZ(rgb)
    wp = ILLUMINANT_WP[illuminant]
    lab = XYZ_to_Lab(xyz, illuminant=wp)
    return lab


# ──────────────────────────────────────────────
# RGB → CAM16-UCS dönüşümü
# ──────────────────────────────────────────────
def rgb_to_cam16ucs(rgb: np.ndarray, illuminant: str = "D65") -> np.ndarray:
    """sRGB (0-1) → CAM16-UCS (J'a'b')."""
    xyz = sRGB_to_XYZ(rgb)
    # CAM16-UCS, XYZ'den doğrudan dönüşüm yapar
    jpapbp = XYZ_to_CAM16UCS(xyz)
    return jpapbp


# ──────────────────────────────────────────────
# Bölge hesaplama (Lab + istatistikler)
# ──────────────────────────────────────────────
def compute_zone_lab(image: Image.Image, illuminant: str = "D65") -> dict:
    """Bir bölge görüntüsünden Lab, LCH, CAM16-UCS ve kalite istatistiklerini hesapla."""
    cells_rgb = image_to_grid_avg_rgb(image)

    # Lab hesaplama
    cells_lab = np.array([rgb_to_lab(c, illuminant) for c in cells_rgb])
    avg_lab = cells_lab.mean(axis=0)
    avg_lch = Lab_to_LCHab(avg_lab)
    avg_rgb_255 = (cells_rgb.mean(axis=0) * 255).astype(int)

    # CAM16-UCS hesaplama
    cells_cam16 = np.array([rgb_to_cam16ucs(c, illuminant) for c in cells_rgb])
    avg_cam16ucs = cells_cam16.mean(axis=0)

    # Görüntü kalite istatistikleri
    lab_std = cells_lab.std(axis=0)
    overall_std = np.mean(lab_std)

    # Outlier tespiti (2σ kuralı)
    lab_mean = cells_lab.mean(axis=0)
    distances = np.sqrt(np.sum((cells_lab - lab_mean) ** 2, axis=1))
    dist_mean = distances.mean()
    dist_std = distances.std()
    outlier_mask = distances > (dist_mean + 2 * dist_std)
    outlier_count = int(outlier_mask.sum())

    # Outlier'sız ortalama (eğer outlier varsa)
    if outlier_count > 0 and outlier_count < len(cells_lab):
        clean_lab = cells_lab[~outlier_mask]
        clean_cam16 = cells_cam16[~outlier_mask]
        avg_lab_clean = clean_lab.mean(axis=0)
        avg_cam16ucs_clean = clean_cam16.mean(axis=0)
    else:
        avg_lab_clean = avg_lab
        avg_cam16ucs_clean = avg_cam16ucs

    return {
        "lab": avg_lab,
        "lab_clean": avg_lab_clean,
        "lch": avg_lch,
        "lch_clean": Lab_to_LCHab(avg_lab_clean),
        "cam16ucs": avg_cam16ucs,
        "cam16ucs_clean": avg_cam16ucs_clean,
        "rgb": avg_rgb_255,
        "quality": {
            "lab_std": lab_std,
            "overall_std": float(overall_std),
            "outlier_count": outlier_count,
            "total_cells": len(cells_lab),
            "is_uniform": overall_std < 3.0,  # Eşik: Lab std < 3.0
        },
    }


# ──────────────────────────────────────────────
# Renk Farkı Hesaplama
# ──────────────────────────────────────────────
def compute_delta(lab1: np.ndarray, lab2: np.ndarray, formula: str = "cmc",
                  cam16ucs1: np.ndarray = None, cam16ucs2: np.ndarray = None) -> dict:
    """
    İki renk değeri arasındaki farkı hesapla.
    formula: 'cmc' → CMC(2:1), 'de2000' → CIEDE2000, 'cam16ucs' → CAM16-UCS
    Döndürür: DE, DL, DC, DH
    """

    if formula == "cam16ucs":
        return _compute_delta_cam16ucs(cam16ucs1, cam16ucs2)
    elif formula == "cmc":
        return _compute_delta_cmc(lab1, lab2)
    else:
        return _compute_delta_de2000(lab1, lab2)


def _compute_delta_cmc(lab1: np.ndarray, lab2: np.ndarray) -> dict:
    """CMC(2:1) renk farkı hesaplama."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2

    de = delta_E_CMC(lab1, lab2, l=2, c=1)

    C1 = np.sqrt(a1**2 + b1**2)
    C2 = np.sqrt(a2**2 + b2**2)
    dL = L2 - L1
    dC = C2 - C1
    dH2 = (a2 - a1)**2 + (b2 - b1)**2 - dC**2
    dH = np.sqrt(max(dH2, 0))

    H1 = np.degrees(np.arctan2(b1, a1))
    if H1 < 0:
        H1 += 360

    T = (0.56 + abs(0.2 * np.cos(np.radians(H1 + 168)))) if (164 <= H1 <= 345) \
        else (0.36 + abs(0.4 * np.cos(np.radians(H1 + 35))))

    SL = 0.511 if L1 < 16 else (0.040975 * L1) / (1 + 0.01765 * L1)
    SC = (0.0638 * C1) / (1 + 0.0131 * C1) + 0.638
    F = np.sqrt(C1**4 / (C1**4 + 1900))
    SH = SC * (F * T + 1 - F)

    return {
        "DE": float(de),
        "DL": float(dL / (2 * SL)),
        "DC": float(dC / (1 * SC)),
        "DH": float(dH / SH),
    }


def _compute_delta_de2000(lab1: np.ndarray, lab2: np.ndarray) -> dict:
    """CIEDE2000 renk farkı hesaplama."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2

    de = float(delta_E(lab1, lab2, method="CIE 2000"))

    C1 = np.sqrt(a1**2 + b1**2)
    C2 = np.sqrt(a2**2 + b2**2)
    mC = (C1 + C2) / 2
    mC7 = mC**7
    G = 0.5 * (1 - np.sqrt(mC7 / (mC7 + 25**7)))
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p = np.sqrt(a1p**2 + b1**2)
    C2p = np.sqrt(a2p**2 + b2**2)

    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360

    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp / 2))

    mLp = (L1 + L2) / 2
    mCp = (C1p + C2p) / 2

    if C1p * C2p == 0:
        mhp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        mhp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        mhp = (h1p + h2p + 360) / 2
    else:
        mhp = (h1p + h2p - 360) / 2

    T = (1 - 0.17 * np.cos(np.radians(mhp - 30))
         + 0.24 * np.cos(np.radians(2 * mhp))
         + 0.32 * np.cos(np.radians(3 * mhp + 6))
         - 0.20 * np.cos(np.radians(4 * mhp - 63)))

    SL = 1 + 0.015 * (mLp - 50)**2 / np.sqrt(20 + (mLp - 50)**2)
    SC = 1 + 0.045 * mCp
    SH = 1 + 0.015 * mCp * T

    return {
        "DE": float(de),
        "DL": float(dLp / SL),
        "DC": float(dCp / SC),
        "DH": float(dHp / SH),
    }


def _compute_delta_cam16ucs(jpapbp1: np.ndarray, jpapbp2: np.ndarray) -> dict:
    """
    CAM16-UCS renk farkı hesaplama.
    J'a'b' uzayında silindirik ayrışım ile DJ', DC', DH' bileşenlerini hesaplar.
    Not: Toleranslar standartlaşmamıştır — referans amaçlıdır.
    """
    de = float(delta_E_CAM16UCS(jpapbp1, jpapbp2))

    J1, a1, b1 = jpapbp1
    J2, a2, b2 = jpapbp2

    # Silindirik ayrışım (LCH benzeri)
    C1 = np.sqrt(a1**2 + b1**2)
    C2 = np.sqrt(a2**2 + b2**2)

    dJ = J2 - J1
    dC = C2 - C1
    dH2 = (a2 - a1)**2 + (b2 - b1)**2 - dC**2
    dH = np.sqrt(max(dH2, 0))

    return {
        "DE": de,
        "DL": float(dJ),   # J' ≈ Lightness
        "DC": float(dC),   # C' = Chroma
        "DH": float(dH),   # H' = Hue
    }


# ──────────────────────────────────────────────
# Tolerans kontrolü
# ──────────────────────────────────────────────
def check_tolerance(value: float, limit: float, is_de: bool = False) -> str:
    """pass / warn / fail döndürür."""
    v = value if is_de else abs(value)
    if v <= limit:
        return "pass"
    elif v <= limit * 1.25:
        return "warn"
    return "fail"


# ──────────────────────────────────────────────
# ΔE yorumlama
# ──────────────────────────────────────────────
def interpret_delta_e(de: float) -> str:
    if de < 0.5:
        return "Fark algılanamaz"
    elif de < 1.0:
        return "Çok az fark"
    elif de < 2.0:
        return "Dikkatle bakınca görülebilir"
    elif de < 3.5:
        return "Eğitimli göz fark eder"
    elif de < 5.0:
        return "Açıkça fark edilir"
    return "Farklı renk olarak algılanır"
