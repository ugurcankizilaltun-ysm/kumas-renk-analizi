# Tekstil Renk Kontrol Sistemi — Araştırma Notları

## 1. Proje Amacı

Sarım makinesine entegre edilecek kamera tabanlı bir renk kontrol sistemi geliştirmek. Sistem, kumaşın sol kanat, orta ve sağ kanat bölgelerindeki renk farklılıklarını (kanat farkı) ve üretim boyunca renk devamlılığını tespit edecek.

---

## 2. Renk Bilimi Temelleri

### 2.1 CIELab Renk Uzayı

RGB kameraların ürettiği veri, insan gözünün renk algısını doğru yansıtmaz. CIELab, insan algısına göre tasarlanmış bir renk uzayıdır:

- **L*** → Açıklık/koyuluk (0 = siyah, 100 = beyaz)
- **a*** → Yeşil-kırmızı ekseni
- **b*** → Mavi-sarı ekseni

Dönüşüm iki adımda yapılır: RGB → XYZ (matris çarpımı + gamma düzeltme) → Lab (referans beyaz noktaya göre normalize + küp kök fonksiyonu).

### 2.2 LCH (Lightness, Chroma, Hue)

Lab uzayının silindirik koordinat versiyonu:

- **L*** → Açıklık (Lab ile aynı)
- **C*** → Kroma/doygunluk = √(a² + b²)
- **h°** → Ton açısı = atan2(b, a)

Tekstil sektöründe renk iletişimi genellikle LCH terimleriyle yapılır: "daha açık/koyu" (L), "daha canlı/mat" (C), "daha kırmızı/yeşil/mavi/sarı" (h).

---

## 3. Renk Farkı Formülleri

### 3.1 CIE76 (ΔE76)

En basit formül — Lab uzayında Öklid mesafesi:

```
ΔE = √( (L₁−L₂)² + (a₁−a₂)² + (b₁−b₂)² )
```

Dezavantajı: İnsan gözü her renk bölgesinde eşit duyarlılığa sahip değil. Mavi bölgede 1 birimlik fark çok belirginken, sarı bölgede fark edilmeyebilir.

### 3.2 CMC(l:c)

1984'te British Society of Dyers and Colourists tarafından geliştirildi. Tekstil sektörünün fiili standardı.

**Çalışma prensibi:** Renk uzayını elipsoid şeklinde tolerans bölgelerine böler. Her rengin etrafındaki kabul edilebilir fark bölgesi farklı büyüklüktedir — koyu renklerde daha büyük, açık renklerde daha küçük.

**Parametreler:**
- l (lightness ağırlığı) ve c (chroma ağırlığı) ayarlanabilir
- Tekstilde genellikle l:c = 2:1 kullanılır (açıklık farkına daha toleranslı)

**Bileşenler:** ΔL/lSL, ΔC/cSC, ΔH/SH — her biri kendi ağırlıklandırma fonksiyonuyla normalize edilir.

### 3.3 CIEDE2000 (ΔE00)

2000 yılında CIE tarafından yayınlanan en güncel standart formül. CMC ve önceki formüllerin eksikliklerini gidermek için 5 temel düzeltme içerir:

1. **SL** — Açıklık ağırlıklandırma (L=50 civarında en hassas)
2. **SC** — Kroma ağırlıklandırma
3. **SH** — Ton ağırlıklandırma
4. **RT** — Rotasyon terimi (mavi bölgedeki algı bozukluğunu düzeltir)
5. **G** — Gri renklerdeki a* eksen düzeltmesi

Mavi tonlarda CMC ciddi hatalar yapabilirken CIEDE2000 bunu çözer.

### 3.4 Yeni Nesil Formüller

| Formül | Yıl | STRESS | Hedef Alan | Durum |
|--------|-----|--------|------------|-------|
| CIE76 | 1976 | ~42.80 | Genel | Tarihi referans |
| CMC 2:1 | 1984 | ~35 | Tekstil | Endüstri standardı |
| CIEDE2000 | 2000 | 29.18 | Genel | CIE standardı |
| DIN99d | 2003 | ~28 | Otomotiv | Alman standardı |
| CAM16-UCS | 2016 | ~27 | Akademik | Araştırma aşamasında |
| Helmlab | 2026 | 23.30 | UI/Ekran | Açık kaynak, akademik |

> **STRESS**: Standardized Residual Sum of Squares — CIE'nin renk farkı formüllerini değerlendirmek için kullandığı metrik. Düşük = daha iyi insan algısı korelasyonu.

### 3.5 Helmlab Değerlendirmesi

Görkem Yıldız tarafından geliştirilen 72 parametreli veri odaklı renk uzayı. COMBVD veri setinde (3.813 renk çifti, 64.000+ insan gözlemi) en düşük STRESS skorunu (23.30) elde etmiş.

**Tekstil için uygun değil çünkü:**
- sRGB/P3 ekran gamutuna optimize edilmiş, fiziksel yüzey renkleri için değil
- Endüstri kabulü yok — tedarik zinciri CMC/CIEDE2000 ile çalışıyor
- Alt veri setlerinin 3/6'sında CIEDE2000'den kötü performans gösteriyor
- Farklı aydınlatma koşullarında (Illuminant C, 2° observer) sorunlu

**Potansiyel kullanım:** Ekran üzerinde renk görselleştirme/gradient üretimi katmanında faydalı olabilir.

---

## 4. Endüstriyel Renk Kontrol Standartları

### 4.1 Nike Apparel Supplier Color Manual (Rev 12.0, Kasım 2017)

**Spektrofotometre Gereksinimleri:**
- Küresel (sphere), d/8° geometri
- 360-700 nm, UV kalibreli
- SCI (Specular Component Included)
- CMC 2:1 formülü
- 10° observer
- D65 birincil, CWF ikincil, A üçüncül ışık kaynağı
- 2 ölçüm ortalaması

**Lab Dip Toleransları (D65):**

| Parametre | Tolerans |
|-----------|----------|
| ΔE CMC | ≤ 0.70 |
| ΔL | ± 0.40 |
| ΔC | ± 0.40 |
| ΔH | ± 0.40 |
| CWF ΔE | ≤ 1.0 |
| A ΔE | ≤ 1.0 |

**Bulk Prodüksiyon Toleransları (D65):**

| Parametre | Tolerans |
|-----------|----------|
| ΔE CMC | ≤ 1.20 |
| ΔL | ± 0.97 |
| ΔC | ± 0.50 |
| ΔH | ± 0.50 |
| CWF ΔE | ≤ 1.50 |
| A ΔE | ≤ 1.50 |

**Diğer Kritik Gereksinimler:**
- Kondisyonlama: Min 2 saat, %65±5 nem, 20°C±2°C
- Farnsworth-Munsell 100 Hue Test skoru ≤ 16
- Kalibrasyon her 8 saatte bir
- Kumaş 4 kat katlama (opaklık)
- Spectro okunamayan malzemeler: şeffaf, heather, mesh, parlak yüzey, floresan

### 4.2 Lacoste Color Management (QC-MO-10 055, Rev D, Mayıs 2019)

**Spektrofotometre Gereksinimleri:**
- Büyük küre, bench-top
- 360-750 nm, 10 nm aralıklar
- SCI, Xenon ışık kaynağı
- CMC 2:1 (CIELch formatında)
- 10° observer
- D65 birincil, F11 (TL84) ikincil
- 3 ölçüm ortalaması (arası ΔE < 0.15)

**Toleranslar:**

| Parametre | Tolerans |
|-----------|----------|
| ΔE CMC | < 1.0 |
| ΔL | < 1.0 |
| ΔC | < 1.0 |
| ΔH | < 0.5 |

**Diğer Kritik Gereksinimler:**
- Kondisyonlama: Min 30 dk, %65±4 nem, 20°C±2°C
- Farnsworth-Munsell: Renk geliştirme 0-16, üretim kontrolü 0-50
- Kalibrasyon her 8 saatte bir, yıllık üretici sertifikasyonu
- Ampül ömrü maks 2500 saat
- Primary Standard (piké) + Secondary Standard (malzeme bazlı) sistemi
- Datacolor Tools yazılımı ile merkezi veri tabanı

### 4.3 Nike vs Lacoste Karşılaştırma

| Özellik | Nike | Lacoste |
|---------|------|---------|
| Formül | CMC 2:1 | CMC 2:1 |
| Lab Dip ΔE | ≤ 0.70 | < 1.0 |
| Prodüksiyon ΔE | ≤ 1.20 | < 1.0 |
| Birincil ışık | D65 | D65 |
| İkincil ışık | CWF (F02) | F11 (TL84) |
| Üçüncül ışık | A (Tungsten) | — |
| Ölçüm sayısı | 2 ort. | 3 ort. |
| Katlama | 4 kat | 2 kat (renk), 4 kat (beyaz) |

---

## 5. Inline Spektrofotometre Seçenekleri

Sarım makinesine entegre edilebilecek cihazlar:

| Cihaz | Üretici | Mesafe | Özellik | Tahmini Fiyat |
|-------|---------|--------|---------|---------------|
| ERX130 | X-Rite | 300mm | 90mm spot, temassız, 4 haftada 1 kalibrasyon | $20-50K |
| VeriColor Spectro | X-Rite | — | Kompakt, uygun fiyat, ortam ışığını dışlar | $10-20K |
| CRX-66 | CHNSpec | 5mm | 45/0 geometri, ΔE tekrarlanabilirlik ≤ 0.02 | $3-8K |
| Colortron | — | — | Hareketli spektrometre, 100 ölçüm/sn, ΔE 0.05 | $50K+ |

**Entegrasyon notu:** Traversing beam ile sol-orta-sağ otomatik tarama yapılabilir. Spektrofotometre seri port veya USB üzerinden veri çıkışı verir.

---

## 6. RGB Kamera vs Spektrofotometre

| Özellik | RGB Kamera | Spektrofotometre |
|---------|-----------|-----------------|
| Veri tipi | 3 kanal (R, G, B) | Dalga boyu bazlı reflektans |
| Tekrarlanabilirlik | ΔE ~1-2 | ΔE 0.02-0.05 |
| Metamerizm | Savunmasız | Etkilenmez |
| Maliyet | Düşük ($500-2K) | Yüksek ($3-50K) |
| Hız | Çok yüksek | 1-100 ölçüm/sn |
| Çözünürlük | Piksel bazlı | Nokta bazlı |
| Kalibrasyon bağımlılığı | Yüksek (aydınlatma kritik) | Düşük (kendi ışık kaynağı) |

---

## 7. Geliştirilen Prototip

### 7.1 Özellikler

- 3 bölge fotoğraf yükleme (sol kanat, orta, sağ kanat)
- Müşteri seçimi: Nike Lab Dip, Nike Prodüksiyon, Lacoste, Özel
- CMC 2:1 ve CIEDE2000 arasında anlık geçiş (switch)
- ΔE, ΔL, ΔC, ΔH ayrı ayrı gösterim ve tolerans kontrolü
- Çoklu ışık kaynağı simülasyonu (D65, CWF, F11, A)
- Bölge bazlı Lab/LCH parametre görüntüleme

### 7.2 Mimari

1. Görüntü yükleme → FileReader ile base64
2. Canvas'a çizim → 8×8 grid ile bölge renk ortalaması
3. RGB → sRGB linearize → XYZ (illuminant bazlı) → Lab
4. Lab → CMC veya CIEDE2000 hesaplama
5. Tolerans karşılaştırma → müşteri presetine göre karar

### 7.3 Sınırlamalar

- RGB kamera verisi spektral veri yerine geçmez
- Aydınlatma ortamı standardize değil
- Metamerizm tespiti yapılamaz
- Endüstriyel seviye hassasiyet sağlanamaz

### 7.4 Geliştirme Yol Haritası

1. Inline spektrofotometre entegrasyonu (seri/USB veri okuma)
2. Gerçek zamanlı sarım makinesi bağlantısı (encoder senkronizasyonu)
3. Renk devamlılığı trend takibi (zaman serisi grafikleri)
4. Referans renk kütüphanesi / dijital standart (QTX) desteği
5. Raporlama ve dışa aktarma (PDF rapor, CSV veri)

---

*Son güncelleme: Nisan 2026*
