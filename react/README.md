# Kumaş Renk Analizi — Fabric Color Analyzer

Tekstil sektörü için kanat farkı ve renk devamlılığı tespit aracı.

## Özellikler

- **Müşteri Presetleri:** Nike (Lab Dip / Prodüksiyon), Lacoste, Özel Tolerans
- **Çift Formül:** CMC 2:1 ve CIEDE2000 arasında anlık geçiş
- **Detaylı Analiz:** ΔE, ΔL, ΔC, ΔH ayrı ayrı tolerans kontrolü
- **Çoklu Işık Kaynağı:** D65, CWF (F02), F11 (TL84), Illuminant A
- **3 Bölge Karşılaştırma:** Sol Kanat ↔ Orta ↔ Sağ Kanat

## Kurulum

```bash
# 1. Proje klasörüne girin
cd fabric-color-analyzer

# 2. Bağımlılıkları yükleyin
npm install

# 3. Geliştirme sunucusunu başlatın
npm start
```

Tarayıcınızda `http://localhost:3000` adresinde açılacaktır.

## Kullanım

1. Müşteri standardını seçin (Nike, Lacoste veya Özel)
2. Kumaşın sol, orta ve sağ bölgelerinin fotoğraflarını yükleyin
3. "Analizi Başlat" butonuna tıklayın
4. Sonuçları inceleyin — CMC/CIEDE2000 arasında switch ile geçiş yapabilirsiniz

## Toleranslar

### Nike — Lab Dip
| ΔE ≤ 0.70 | ΔL ± 0.40 | ΔC ± 0.40 | ΔH ± 0.40 |

### Nike — Prodüksiyon
| ΔE ≤ 1.20 | ΔL ± 0.97 | ΔC ± 0.50 | ΔH ± 0.50 |

### Lacoste
| ΔE < 1.0 | ΔL < 1.0 | ΔC < 1.0 | ΔH < 0.5 |

## Teknoloji

- React 18
- CMC(l:c) renk farkı formülü (ISO 105-J03)
- CIEDE2000 renk farkı formülü (CIE DE2000)
- CIELab / LCH renk uzayları
- Çoklu illuminant white point desteği

## Not

Bu bir prototip uygulamadır. RGB kamera verisi endüstriyel spektrofotometre hassasiyetine ulaşamaz. Üretim ortamında inline spektrofotometre (X-Rite ERX130, CHNSpec CRX-66 vb.) ile kullanılması önerilir.
