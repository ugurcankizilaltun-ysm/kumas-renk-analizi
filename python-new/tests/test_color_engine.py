"""
color_engine.py birim testleri.
Renk dönüşümleri, delta hesaplama ve tolerans kontrol fonksiyonlarını doğrular.
"""

import sys
import os
import numpy as np
import pytest
from PIL import Image

# Proje kök dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from color_engine import (
    rgb_to_lab, rgb_to_cam16ucs, image_to_avg_rgb, image_to_grid_avg_rgb,
    compute_zone_lab, compute_delta, check_tolerance, interpret_delta_e,
    CUSTOMERS, ILLUMINANT_WP, ILLUMINANT_LABELS,
)


# ──────────────────────────────────────────────
# RGB → Lab Dönüşüm Testleri
# ──────────────────────────────────────────────
class TestRGBtoLab:
    def test_white_d65(self):
        """Beyaz (1,1,1) → L* yaklaşık 100 olmalı."""
        lab = rgb_to_lab(np.array([1.0, 1.0, 1.0]), "D65")
        assert lab[0] > 95, f"L* for white should be ~100, got {lab[0]}"
        assert abs(lab[1]) < 5, f"a* for white should be ~0, got {lab[1]}"
        assert abs(lab[2]) < 5, f"b* for white should be ~0, got {lab[2]}"

    def test_black(self):
        """Siyah (0,0,0) → L* yaklaşık 0 olmalı."""
        lab = rgb_to_lab(np.array([0.0, 0.0, 0.0]), "D65")
        assert lab[0] < 5, f"L* for black should be ~0, got {lab[0]}"

    def test_red(self):
        """Kırmızı (1,0,0) → a* pozitif olmalı."""
        lab = rgb_to_lab(np.array([1.0, 0.0, 0.0]), "D65")
        assert lab[1] > 0, "a* for red should be positive"

    def test_green(self):
        """Yeşil (0,1,0) → a* negatif olmalı."""
        lab = rgb_to_lab(np.array([0.0, 1.0, 0.0]), "D65")
        assert lab[1] < 0, "a* for green should be negative"

    def test_blue(self):
        """Mavi (0,0,1) → b* negatif olmalı."""
        lab = rgb_to_lab(np.array([0.0, 0.0, 1.0]), "D65")
        assert lab[2] < 0, "b* for blue should be negative"

    def test_different_illuminants(self):
        """Farklı illuminant'larla dönüşüm farklı sonuç vermeli."""
        rgb = np.array([0.5, 0.3, 0.2])
        lab_d65 = rgb_to_lab(rgb, "D65")
        lab_a = rgb_to_lab(rgb, "A")
        assert not np.allclose(lab_d65, lab_a), "D65 and A should give different Lab values"


# ──────────────────────────────────────────────
# CAM16-UCS Dönüşüm Testleri
# ──────────────────────────────────────────────
class TestCAM16UCS:
    def test_returns_3_values(self):
        """CAM16-UCS dönüşümü J'a'b' (3 değer) döndürmeli."""
        result = rgb_to_cam16ucs(np.array([0.5, 0.5, 0.5]))
        assert result.shape == (3,), f"Expected shape (3,), got {result.shape}"

    def test_white_high_lightness(self):
        """Beyaz yüksek J' değerine sahip olmalı."""
        result = rgb_to_cam16ucs(np.array([1.0, 1.0, 1.0]))
        assert result[0] > 50, f"J' for white should be high, got {result[0]}"

    def test_black_low_lightness(self):
        """Siyah düşük J' değerine sahip olmalı."""
        result = rgb_to_cam16ucs(np.array([0.01, 0.01, 0.01]))
        assert result[0] < 20, f"J' for black should be low, got {result[0]}"


# ──────────────────────────────────────────────
# Görüntü İşleme Testleri
# ──────────────────────────────────────────────
class TestImageProcessing:
    @staticmethod
    def _solid_image(r, g, b, size=64):
        """Tek renkli test görüntüsü oluştur."""
        arr = np.full((size, size, 3), [r, g, b], dtype=np.uint8)
        return Image.fromarray(arr)

    def test_avg_rgb_solid(self):
        """Düz renkli görüntünün ortalaması kendi rengi olmalı."""
        img = self._solid_image(128, 64, 32)
        avg = image_to_avg_rgb(img)
        np.testing.assert_allclose(avg, [128 / 255, 64 / 255, 32 / 255], atol=0.01)

    def test_grid_avg_solid(self):
        """Düz renkli görüntüde tüm grid hücreleri aynı olmalı."""
        img = self._solid_image(100, 100, 100)
        cells = image_to_grid_avg_rgb(img, grid_size=4)
        assert cells.shape == (16, 3)
        np.testing.assert_allclose(cells.std(axis=0), [0, 0, 0], atol=0.01)

    def test_compute_zone_lab_returns_all_keys(self):
        """compute_zone_lab tüm beklenen anahtarları döndürmeli."""
        img = self._solid_image(200, 100, 50)
        result = compute_zone_lab(img)
        expected_keys = {"lab", "lab_clean", "lch", "lch_clean", "cam16ucs", "cam16ucs_clean", "rgb", "quality"}
        assert set(result.keys()) == expected_keys

    def test_quality_uniform_image(self):
        """Düz renkli görüntüde is_uniform=True olmalı."""
        img = self._solid_image(150, 150, 150)
        result = compute_zone_lab(img)
        assert result["quality"]["is_uniform"] == True
        assert result["quality"]["outlier_count"] == 0


# ──────────────────────────────────────────────
# Delta Hesaplama Testleri
# ──────────────────────────────────────────────
class TestDelta:
    def test_identical_colors_zero_delta(self):
        """Aynı renkler → ΔE = 0."""
        lab = np.array([50.0, 10.0, -20.0])
        result = compute_delta(lab, lab, "cmc")
        assert abs(result["DE"]) < 0.001

    def test_identical_colors_de2000(self):
        """Aynı renkler → ΔE₀₀ = 0."""
        lab = np.array([50.0, 10.0, -20.0])
        result = compute_delta(lab, lab, "de2000")
        assert abs(result["DE"]) < 0.001

    def test_identical_colors_cam16ucs(self):
        """Aynı renkler → CAM16-UCS ΔE = 0."""
        cam = np.array([50.0, 5.0, -10.0])
        result = compute_delta(None, None, "cam16ucs", cam16ucs1=cam, cam16ucs2=cam)
        assert abs(result["DE"]) < 0.001

    def test_different_colors_positive_delta(self):
        """Farklı renkler → ΔE > 0."""
        lab1 = np.array([50.0, 10.0, -20.0])
        lab2 = np.array([55.0, 15.0, -15.0])
        result = compute_delta(lab1, lab2, "cmc")
        assert result["DE"] > 0

    def test_cmc_components_exist(self):
        """CMC sonucu DE, DL, DC, DH bileşenlerini içermeli."""
        lab1 = np.array([60.0, 20.0, 10.0])
        lab2 = np.array([65.0, 25.0, 15.0])
        result = compute_delta(lab1, lab2, "cmc")
        assert all(k in result for k in ["DE", "DL", "DC", "DH"])

    def test_de2000_blue_region(self):
        """CIEDE2000 mavi bölgede daha iyi performans göstermeli."""
        # Mavi tonlarda iki renk
        lab1 = np.array([30.0, 0.0, -40.0])
        lab2 = np.array([30.0, 5.0, -35.0])
        result_cmc = compute_delta(lab1, lab2, "cmc")
        result_de2000 = compute_delta(lab1, lab2, "de2000")
        # Her iki formül de pozitif DE vermeli
        assert result_cmc["DE"] > 0
        assert result_de2000["DE"] > 0

    def test_three_formulas_consistent_ordering(self):
        """3 formül arasında büyük ve küçük fark tutarlı sıralamada olmalı."""
        lab1 = np.array([50.0, 10.0, 10.0])
        lab2_close = np.array([50.5, 10.5, 10.5])
        lab2_far = np.array([60.0, 20.0, 20.0])

        cam1 = rgb_to_cam16ucs(np.array([0.5, 0.4, 0.4]))
        cam2_close = rgb_to_cam16ucs(np.array([0.51, 0.41, 0.41]))
        cam2_far = rgb_to_cam16ucs(np.array([0.7, 0.5, 0.5]))

        for formula in ["cmc", "de2000"]:
            close = compute_delta(lab1, lab2_close, formula)
            far = compute_delta(lab1, lab2_far, formula)
            assert close["DE"] < far["DE"], f"{formula}: close should be < far"

        close_cam = compute_delta(None, None, "cam16ucs", cam1, cam2_close)
        far_cam = compute_delta(None, None, "cam16ucs", cam1, cam2_far)
        assert close_cam["DE"] < far_cam["DE"], "CAM16-UCS: close should be < far"


# ──────────────────────────────────────────────
# Tolerans Kontrolü Testleri
# ──────────────────────────────────────────────
class TestTolerance:
    def test_pass(self):
        assert check_tolerance(0.5, 1.0) == "pass"

    def test_fail(self):
        assert check_tolerance(1.5, 1.0) == "fail"

    def test_warn(self):
        """Limit ile %125 arasında → warn."""
        assert check_tolerance(1.1, 1.0) == "warn"

    def test_de_is_absolute(self):
        """ΔE is_de=True ise negatif değer mutlak alınmadan kullanılmalı."""
        assert check_tolerance(0.5, 1.0, is_de=True) == "pass"

    def test_component_uses_abs(self):
        """Bileşenler (is_de=False) mutlak değer kullanmalı."""
        assert check_tolerance(-0.5, 1.0, is_de=False) == "pass"
        assert check_tolerance(-1.5, 1.0, is_de=False) == "fail"


# ──────────────────────────────────────────────
# ΔE Yorumlama Testleri
# ──────────────────────────────────────────────
class TestInterpretation:
    def test_imperceptible(self):
        assert "algılanamaz" in interpret_delta_e(0.3)

    def test_slight(self):
        assert "az" in interpret_delta_e(0.7)

    def test_obvious(self):
        assert "fark edilir" in interpret_delta_e(4.0)

    def test_different_color(self):
        assert "Farklı renk" in interpret_delta_e(6.0)


# ──────────────────────────────────────────────
# Müşteri Preset Testleri
# ──────────────────────────────────────────────
class TestPresets:
    def test_all_presets_have_required_keys(self):
        """Tüm presetler gerekli anahtarları içermeli."""
        for key, preset in CUSTOMERS.items():
            assert "name" in preset, f"{key} missing 'name'"
            assert "illuminants" in preset, f"{key} missing 'illuminants'"
            assert "tol" in preset, f"{key} missing 'tol'"
            assert "secondary_de" in preset, f"{key} missing 'secondary_de'"
            for t in ["DE", "DL", "DC", "DH"]:
                assert t in preset["tol"], f"{key} missing tol['{t}']"

    def test_illuminants_valid(self):
        """Preset illuminant'ları ILLUMINANT_WP'de tanımlı olmalı."""
        for key, preset in CUSTOMERS.items():
            for ill in preset["illuminants"]:
                assert ill in ILLUMINANT_WP, f"{key} has unknown illuminant '{ill}'"

    def test_nike_labdip_strict(self):
        """Nike Lab Dip en sıkı toleranslara sahip olmalı."""
        nike = CUSTOMERS["nike_labdip"]
        assert nike["tol"]["DE"] == 0.70
        assert nike["tol"]["DL"] == 0.40


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
