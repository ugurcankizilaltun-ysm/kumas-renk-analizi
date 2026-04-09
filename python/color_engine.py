"""
Renk bilimi motoru — colour-science kütüphanesi üzerinde çalışır.
CMC(2:1), CIEDE2000, çoklu illuminant desteği.
"""

import numpy as np
from colour import (
    XYZ_to_Lab,
    sRGB_to_XYZ,
    delta_E,
)
from colour.difference import delta_E_CMC
from colour.models import Lab_to_LCHab
from PIL import Image

# ──────────────────────────────────────────────
# Illuminant beyaz noktaları (CIE 1964 10° observer)
# ──────────────────────────────────────────────
ILLUMINANT_WP = {
    "D65": np.array([0.94811, 1.00000, 1.07304]),  # 10° observer
    "CWF": np.array([0.99186, 1.00000, 0.67393]),
    "F11": np.array([1.00962, 1.00000, 0.64350]),
    "A":   np.array([1.11144, 1.00000, 0.35200]),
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
# Görüntüden ortalama renk çıkarma
# ──────────────────────────────────────────────
def image_to_avg_rgb(image: Image.Image) -> np.ndarray:
    """PIL Image → ortalama RGB (0-1 aralığında)."""
    arr = np.asarray(image.convert("RGB"), dtype=np.float64) / 255.0
    return arr.reshape(-1, 3).mean(axis=0)


def image_to_grid_avg_rgb(image: Image.Image, grid_size: int = 8) -> np.ndarray:
    """Görüntüyü grid_size x grid_size hücreye böl, her hücrenin ort. RGB'sini al, genel ortalamayı döndür."""
    arr = np.asarray(image.convert("RGB"), dtype=np.float64) / 255.0
    h, w, _ = arr.shape
    ch, cw = h // grid_size, w // grid_size
    cells = []
    for gy in range(grid_size):
        for gx in range(grid_size):
            cell = arr[gy * ch:(gy + 1) * ch, gx * cw:(gx + 1) * cw]
            cells.append(cell.reshape(-1, 3).mean(axis=0))
    return np.array(cells)  # (64, 3)


# ──────────────────────────────────────────────
# RGB → Lab dönüşümü (illuminant bazlı)
# ──────────────────────────────────────────────
def rgb_to_lab(rgb: np.ndarray, illuminant: str = "D65") -> np.ndarray:
    """sRGB (0-1) → CIELab. Belirtilen illuminant white point kullanır."""
    xyz = sRGB_to_XYZ(rgb)
    wp = ILLUMINANT_WP[illuminant]
    lab = XYZ_to_Lab(xyz, illuminant=wp)
    return lab


def compute_zone_lab(image: Image.Image, illuminant: str = "D65") -> dict:
    """Bir bölge görüntüsünden Lab ve LCH parametrelerini hesapla."""
    cells_rgb = image_to_grid_avg_rgb(image)
    cells_lab = np.array([rgb_to_lab(c, illuminant) for c in cells_rgb])
    avg_lab = cells_lab.mean(axis=0)
    avg_lch = Lab_to_LCHab(avg_lab)
    avg_rgb_255 = (cells_rgb.mean(axis=0) * 255).astype(int)
    return {
        "lab": avg_lab,
        "lch": avg_lch,
        "rgb": avg_rgb_255,
    }


# ──────────────────────────────────────────────
# Renk Farkı Hesaplama
# ──────────────────────────────────────────────
def compute_delta(lab1: np.ndarray, lab2: np.ndarray, formula: str = "cmc") -> dict:
    """
    İki Lab değeri arasındaki renk farkını hesapla.
    formula: 'cmc' → CMC(2:1), 'de2000' → CIEDE2000
    Döndürür: DE, DL, DC, DH
    """
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2

    if formula == "cmc":
        # colour-science CMC hesaplama
        de = delta_E_CMC(lab1, lab2, l=2, c=1)
        # CMC bileşenlerini manuel hesapla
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
    else:
        # CIEDE2000
        de = float(delta_E(lab1, lab2, method="CIE 2000"))
        # CIEDE2000 bileşenleri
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
