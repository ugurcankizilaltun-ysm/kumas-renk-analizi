"""
Spektrofotometre veri ithalatı.
QTX (Datacolor XML) ve CSV (X-Rite/CHNSpec) formatları desteklenir.
Spektral reflektans verisini Lab değerlerine dönüştürür.
"""

import csv
import io
import xml.etree.ElementTree as ET
from typing import Optional

import numpy as np

try:
    from colour import SpectralDistribution, sd_to_XYZ, XYZ_to_Lab
    HAS_COLOUR = True
except ImportError:
    HAS_COLOUR = False


# ──────────────────────────────────────────────
# QTX (Datacolor XML) Parser
# ──────────────────────────────────────────────
def parse_qtx(file_content: str) -> list[dict]:
    """
    Datacolor QTX dosyasını parse et.
    Her standart/ölçüm için isim ve spektral reflektans verisini döndürür.

    QTX format yapısı (basitleştirilmiş):
    <ColorDatabase>
      <Standard>
        <Name>...</Name>
        <SpectralData>
          <Wavelength>360</Wavelength>
          <Reflectance>0.0512</Reflectance>
          ...
        </SpectralData>
      </Standard>
    </ColorDatabase>
    """
    results = []
    try:
        root = ET.fromstring(file_content)

        for standard in root.iter("Standard"):
            name_elem = standard.find("Name")
            name = name_elem.text if name_elem is not None else "Unnamed"

            spectral = {}
            for sd in standard.iter("SpectralData"):
                wavelengths = sd.findall("Wavelength")
                reflectances = sd.findall("Reflectance")

                if wavelengths and reflectances:
                    for wl, ref in zip(wavelengths, reflectances):
                        try:
                            spectral[float(wl.text)] = float(ref.text)
                        except (ValueError, TypeError):
                            continue

            # Alternatif yapı: tek tek WavelengthReflectance çiftleri
            if not spectral:
                for wr in standard.iter("WavelengthReflectance"):
                    wl = wr.find("Wavelength")
                    ref = wr.find("Reflectance")
                    if wl is not None and ref is not None:
                        try:
                            spectral[float(wl.text)] = float(ref.text)
                        except (ValueError, TypeError):
                            continue

            if spectral:
                results.append({
                    "name": name,
                    "spectral": spectral,
                })
    except ET.ParseError:
        pass

    return results


# ──────────────────────────────────────────────
# CSV Parser (X-Rite / CHNSpec)
# ──────────────────────────────────────────────
def parse_spectral_csv(file_content: str) -> list[dict]:
    """
    Spektrofotometre CSV çıktısını parse et.

    Beklenen formatlar:
    Format 1 (satır bazlı):
        Wavelength, 360, 370, 380, ..., 700
        Sample1, 0.05, 0.06, 0.08, ..., 0.12

    Format 2 (sütun bazlı):
        Wavelength, Sample1, Sample2
        360, 0.05, 0.06
        370, 0.06, 0.07
        ...
    """
    results = []
    reader = csv.reader(io.StringIO(file_content))
    rows = list(reader)

    if not rows or len(rows) < 2:
        return results

    # Format tespiti: ilk satırda sayısal değerler varsa satır bazlı
    header = rows[0]
    try:
        # İlk satır dalga boyları içeriyor mu? (2. elemandan itibaren)
        wavelengths = [float(h.strip()) for h in header[1:] if h.strip()]
        if wavelengths and wavelengths[0] >= 300:
            # Format 1: Satır bazlı
            for row in rows[1:]:
                if len(row) < 2:
                    continue
                name = row[0].strip()
                spectral = {}
                for wl, val in zip(wavelengths, row[1:]):
                    try:
                        spectral[wl] = float(val.strip())
                    except (ValueError, IndexError):
                        continue
                if spectral:
                    results.append({"name": name, "spectral": spectral})
            return results
    except ValueError:
        pass

    # Format 2: Sütun bazlı
    sample_names = [h.strip() for h in header[1:] if h.strip()]
    sample_spectral = {name: {} for name in sample_names}

    for row in rows[1:]:
        if len(row) < 2:
            continue
        try:
            wl = float(row[0].strip())
            for idx, name in enumerate(sample_names):
                if idx + 1 < len(row):
                    sample_spectral[name][wl] = float(row[idx + 1].strip())
        except (ValueError, IndexError):
            continue

    for name, spectral in sample_spectral.items():
        if spectral:
            results.append({"name": name, "spectral": spectral})

    return results


# ──────────────────────────────────────────────
# Spektral → Lab Dönüşümü
# ──────────────────────────────────────────────
def spectral_to_lab(spectral_data: dict, illuminant_name: str = "D65") -> Optional[np.ndarray]:
    """
    Spektral reflektans verisini CIELab'a dönüştür.

    Args:
        spectral_data: {wavelength: reflectance} dict
        illuminant_name: "D65", "A", vb.

    Returns:
        np.ndarray [L*, a*, b*] veya None (colour-science yoksa)
    """
    if not HAS_COLOUR:
        return None

    if not spectral_data:
        return None

    # SpectralDistribution oluştur
    wavelengths = sorted(spectral_data.keys())
    values = [spectral_data[wl] for wl in wavelengths]

    sd = SpectralDistribution(
        dict(zip(wavelengths, values)),
        name="measurement",
    )

    # XYZ'e dönüştür
    XYZ = sd_to_XYZ(sd)

    # Lab'a dönüştür
    # Illuminant beyaz noktaları (CIE 1964 10° observer)
    from color_engine import ILLUMINANT_WP
    wp = ILLUMINANT_WP.get(illuminant_name, ILLUMINANT_WP["D65"])
    lab = XYZ_to_Lab(XYZ / 100, illuminant=wp)

    return lab


def spectral_to_multi_illuminant_lab(spectral_data: dict, illuminants: list[str]) -> dict:
    """Spektral veriyi birden fazla illuminant altında Lab'a dönüştür."""
    results = {}
    for ill in illuminants:
        lab = spectral_to_lab(spectral_data, ill)
        if lab is not None:
            results[ill] = lab
    return results
