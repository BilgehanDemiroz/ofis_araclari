# Dosya Araç Kutusu (Yerel / Offline)

Tamamen bilgisayarınızda çalışan, ofis dosyaları için 10 araçlık bir Tkinter uygulaması.
**Hiçbir dosya internete / bir web sitesine / bir AI servisine gönderilmez.**

## Araçlar

| Araç | Ne yapar | Ekstra kurulum |
|---|---|---|
| Dosya -> Excel | PDF/görüntü/Word'den OCR + tablo çıkarıp Excel'e yazar | Tesseract, Poppler |
| Word -> PDF | .docx/.doc dosyasını PDF'e çevirir | **LibreOffice** |
| PDF -> Word | Metin katmanlı PDF'i düzenlenebilir Word'e çevirir | — (sadece pip) |
| PDF Birleştir | Birden çok PDF'i tek dosyada birleştirir | — (sadece pip) |
| PDF Böl | PDF'i sayfa sayfa veya aralıklara böler | — (sadece pip) |
| PDF Sıkıştır | PDF boyutunu küçültür | **Ghostscript** |
| Resim -> PDF | Görüntüleri tek PDF'e çevirir | — (sadece pip) |
| PDF -> Resim | PDF sayfalarını PNG/JPG olarak kaydeder | Poppler |
| Filigran Ekle | PDF'e çapraz metin filigranı ekler | — (sadece pip) |
| PDF Şifrele / Kaldır | PDF'e şifre koyar veya kaldırır | — (sadece pip) |

## 1) Python paketlerini kur

```bash
pip install -r requirements.txt
```

## 2) Harici programları kur

Bazı araçlar, Python paketi olmayan, ayrıca kurulması gereken sistem programlarına
ihtiyaç duyar. Program açıldığında, ilgili aracın sekmesinde eksik bir program varsa
turuncu bir uyarı gösterir — o aracı kullanmak istemiyorsanız kurmanıza gerek yok.

### Tesseract OCR (Dosya -> Excel aracı için)
- **Windows:** https://github.com/UB-Mannheim/tesseract/wiki adresinden kurucuyu indirip kurun.
  Türkçe dil paketini de seçtiğinizden emin olun.
- **macOS:** `brew install tesseract tesseract-lang`
- **Linux (Debian/Ubuntu):** `sudo apt install tesseract-ocr tesseract-ocr-tur`

### Poppler (Dosya -> Excel ve PDF -> Resim araçları için)
- **Windows:** https://github.com/oschwartz10612/poppler-windows/releases adresinden indirip
  bir klasöre çıkarın, `bin` klasörünü PATH'e ekleyin.
- **macOS:** `brew install poppler`
- **Linux (Debian/Ubuntu):** `sudo apt install poppler-utils`

### LibreOffice (yalnızca Word -> PDF aracı için)
- **Windows/macOS:** https://www.libreoffice.org/download/download/ adresinden kurun.
- **Linux (Debian/Ubuntu):** `sudo apt install libreoffice`

Not: Word -> PDF için gerçek MS Word değil, LibreOffice kullanılıyor; böylece
bilgisayarınızda Word kurulu olmasa bile çalışır.

### Ghostscript (yalnızca PDF Sıkıştır aracı için)
- **Windows:** https://ghostscript.com/releases/gsdnld.html adresinden kurun.
- **macOS:** `brew install ghostscript`
- **Linux (Debian/Ubuntu):** `sudo apt install ghostscript`

## 3) Uygulamayı çalıştır

```bash
python main.py
```

Soldaki listeden bir araç seçin, sağdaki panelde dosyalarınızı belirleyip
"Çalıştır"a basın. İşlem durumu alttaki log kutusunda görünür.

## Proje yapısı

```
ofis_araclari/
├── main.py                    # Ana kabuk pencere (araç listesi + seçilen aracın paneli)
├── base.py                    # Tüm araçların ortak arayüz iskeleti (BaseToolFrame)
├── requirements.txt
├── README.md
└── tools/
    ├── excel_converter.py     # Dosya -> Excel (arayüz)
    ├── ocr_excel_core.py      # Dosya -> Excel (OCR/tablo çıkarım mantığı)
    ├── word_to_pdf.py
    ├── pdf_to_word.py
    ├── pdf_merge.py
    ├── pdf_split.py
    ├── pdf_compress.py
    ├── image_to_pdf.py
    ├── pdf_to_image.py
    ├── watermark.py
    └── pdf_encrypt.py
```

Yeni bir araç eklemek için: `tools/` klasörüne `BaseToolFrame`'den türeyen yeni
bir sınıf yazıp `main.py`'deki `TOOLS` listesine eklemeniz yeterli — log kutusu,
"Çalıştır" butonu, arka planda thread çalıştırma ve hata gösterimi otomatik gelir.
