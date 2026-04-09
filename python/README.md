# 🧵 Kumaş Renk Analizi — Python

Tekstil sektörü için kanat farkı ve renk devamlılığı tespit aracı.  
`colour-science` kütüphanesi üzerinde çalışır. Streamlit arayüzü ile kullanılır.

## Kurulum

```bash
# 1. Sanal ortam oluştur (önerilir)
python -m venv venv
source venv/bin/activate        # macOS/Linux
# venv\Scripts\activate          # Windows

# 2. Bağımlılıkları yükle
pip install -r requirements.txt

# 3. Uygulamayı başlat
streamlit run app.py
```

Tarayıcıda `http://localhost:8501` adresinde açılır.

## Proje Yapısı

```
fabric-color-analyzer-python/
├── app.py              ← Streamlit ana uygulama (UI + iş mantığı)
├── color_engine.py     ← Renk bilimi motoru (Lab, CMC, CIEDE2000)
├── requirements.txt    ← Python bağımlılıkları
└── README.md
```

## Özellikler

| Özellik | Açıklama |
|---------|----------|
| Müşteri Presetleri | Nike (Lab Dip / Prodüksiyon), Lacoste, Özel |
| Çift Formül | CMC 2:1 ↔ CIEDE2000 arasında anlık geçiş |
| Detaylı Analiz | ΔE, ΔL, ΔC, ΔH ayrı ayrı tolerans kontrolü |
| Çoklu Işık Kaynağı | D65, CWF (F02), F11 (TL84), Illuminant A |
| 3 Bölge | Sol Kanat ↔ Orta ↔ Sağ Kanat karşılaştırması |
| CSV Export | Sonuçları CSV olarak indirme |
| Veri Tablosu | Tüm karşılaştırmaların detaylı tablosu |

## Kullanılan Kütüphaneler

| Kütüphane | Amaç |
|-----------|------|
| [colour-science](https://www.colour-science.org/) | CIELab dönüşümü, CMC, CIEDE2000, LCH |
| [streamlit](https://streamlit.io/) | Web arayüzü |
| [Pillow](https://pillow.readthedocs.io/) | Görüntü işleme |
| [numpy](https://numpy.org/) | Sayısal hesaplama |

## Tolerans Referansı

### Nike — Lab Dip
| ΔE ≤ 0.70 | ΔL ± 0.40 | ΔC ± 0.40 | ΔH ± 0.40 |

### Nike — Prodüksiyon
| ΔE ≤ 1.20 | ΔL ± 0.97 | ΔC ± 0.50 | ΔH ± 0.50 |

### Lacoste
| ΔE < 1.0 | ΔL < 1.0 | ΔC < 1.0 | ΔH < 0.5 |
