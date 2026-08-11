#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ocr_excel_core.py
==================
Dosya -> Excel dönüştürücünün saf mantığı (GUI içermez).
Bu dosya, kullanıcının orijinal "Dosya -> Excel Dönüştürücü" programındaki
OCR / tablo ayrıştırma / Excel yazma mantığının aynısıdır; sadece Tk
arayüz sınıfları (App, PreviewWindow) buradan çıkarılıp tools/excel_converter.py
içine taşınmıştır ki bu modül diğer araçlarla aynı BaseToolFrame iskeletini
kullanabilsin.
"""

import os
from pathlib import Path

import re
import pytesseract

if os.name == 'nt':
    local_appdata = os.environ.get("LOCALAPPDATA", "")
    common_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.join(local_appdata, "Programs", "Tesseract-OCR", "tesseract.exe") if local_appdata else "",
    ]
    for p in common_paths:
        if p and os.path.exists(p):
            pytesseract.pytesseract.tesseract_cmd = p
            break


# ----------------------------------------------------------------------
# PDF ISLEME
# ----------------------------------------------------------------------

def pdf_has_text_layer(pdf_path):
    """PDF'te seçilebilir/gerçek metin var mı, yoksa taranmış görüntü mü
    olduğunu anlamaya çalışır."""
    import pdfplumber

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages[:3]:
            text = page.extract_text() or ""
            if len(text.strip()) > 20:
                return True
    return False


def extract_tables_from_pdf(pdf_path, logger):
    """Metin katmanlı PDF'lerden tabloları (varsa) veya düz metni satır
    satır çıkarır."""
    import pdfplumber

    sheets = {}
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            logger(f"  Sayfa {i} okunuyor...")
            rows = []
            found_tables = page.find_tables()

            if found_tables:
                table_bboxes = [ft.bbox for ft in found_tables]
                for ft in found_tables:
                    rows.extend(ft.extract())
                    rows.append([])

                def _in_any_table(word):
                    x0, top, x1, bottom = word["x0"], word["top"], word["x1"], word["bottom"]
                    for (tx0, ttop, tx1, tbottom) in table_bboxes:
                        if x0 >= tx0 - 1 and x1 <= tx1 + 1 and top >= ttop - 1 and bottom <= tbottom + 1:
                            return True
                    return False

                outside_words = [w for w in page.extract_words() if not _in_any_table(w)]
                if outside_words:
                    outside_words.sort(key=lambda w: (round(w["top"]), w["x0"]))
                    lines, cur_line, cur_top = [], [], None
                    for w in outside_words:
                        if cur_top is None or abs(w["top"] - cur_top) > 3:
                            if cur_line:
                                lines.append(cur_line)
                            cur_line, cur_top = [w], w["top"]
                        else:
                            cur_line.append(w)
                    if cur_line:
                        lines.append(cur_line)

                    if rows and rows[-1] != []:
                        rows.append([])
                    for line in lines:
                        rows.append([" ".join(w["text"] for w in line)])
            else:
                text = page.extract_text() or ""
                for line in text.splitlines():
                    rows.append([line])

            sheets[f"Sayfa{i}"] = rows
    return sheets


def _extract_dominant_embedded_image(page):
    """Eğer bir PDF sayfası aslında tek bir gömülü resmi kaplıyorsa (örn.
    ekran görüntüsü yapıştırılmış bir sayfa), o resmi OLDUĞU GİBİ (native
    çözünürlükte) döndürür. Sayfayı sabit bir DPI'da yeniden render etmek,
    zaten düşük çözünürlüklü bir kaynağı ikinci kez bulanıklaştırır --
    bunun yerine orijinal piksellere doğrudan erişmek OCR kalitesini
    ciddi şekilde artırır. Uygun bir görüntü yoksa None döner."""
    from PIL import Image
    import io

    try:
        images = page.images
    except Exception:
        return None
    if not images:
        return None

    # Sayfanın büyük kısmını kaplayan en büyük resmi seç
    page_area = max(page.width * page.height, 1)
    best = None
    best_area = 0
    for im in images:
        area = max(im["x1"] - im["x0"], 0) * max(im["bottom"] - im["top"], 0)
        if area > best_area:
            best_area = area
            best = im

    if best is None or best_area < 0.5 * page_area:
        return None

    try:
        stream = best["stream"]
        pil_img = None
        
        # 1. Deneme: Orijinal sıkıştırılmış halini (genelde JPEG/DCT) açmayı dene
        try:
            pil_img = Image.open(io.BytesIO(stream.get_rawdata()))
        except Exception:
            pass
            
        # 2. Deneme: Sıkıştırılmamış veriyi açmayı dene (PNG/FlateDecode türevleri için)
        if pil_img is None:
            try:
                pil_img = Image.open(io.BytesIO(stream.get_data()))
            except Exception:
                pass
                
        # 3. Deneme: Başlık bilgisi (header) olmayan ham pikselleri (FlateDecode) boyutlarla oluştur
        if pil_img is None:
            raw = stream.get_data()
            width = best.get("width")
            height = best.get("height")
            bpc = stream.attrs.get("BitsPerComponent", 8)
            if width and height and bpc == 8:
                if len(raw) == width * height * 3:
                    pil_img = Image.frombytes("RGB", (width, height), raw)
                elif len(raw) == width * height:
                    pil_img = Image.frombytes("L", (width, height), raw)
        
        if pil_img:
            pil_img.load()
            return pil_img.convert("RGB")
        return None
    except Exception:
        return None


def ocr_pdf(pdf_path, logger, lang="tur+eng"):
    """Taranmış / görüntü tabanlı PDF'i sayfa sayfa resme çevirip OCR
    uygular. Sayfa aslında tek bir gömülü görüntüyse, o görüntüyü
    NATIVE çözünürlükte doğrudan kullanır (daha net OCR için)."""
    import pdfplumber
    from pdf2image import convert_from_path

    sheets = {}
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            logger(f"  Sayfa {i}/{len(pdf.pages)} OCR ile okunuyor...")
            native_img = _extract_dominant_embedded_image(page)
            if native_img is not None:
                logger("    (gömülü görüntü native çözünürlükte kullanılıyor)")
                img = native_img
            else:
                try:
                    images = convert_from_path(
                        pdf_path, dpi=400, first_page=i, last_page=i
                    )
                    img = images[0]
                except Exception as e:
                    raise RuntimeError(
                        "PDF resme çevrilemedi. 'poppler' kurulu olmayabilir. "
                        "README.md dosyasındaki kurulum adımlarına bakın.\n"
                        f"Ayrıntı: {e}"
                    )
            rows = ocr_image_to_rows(img, lang=lang)
            sheets[f"Sayfa{i}"] = rows
    return sheets


# ----------------------------------------------------------------------
# GORSEL (FOTOGRAF/TARAMA) ISLEME
# ----------------------------------------------------------------------

def _autocrop_to_content(pil_image, padding=20):
    """Görüntünün etrafındaki büyük boş beyaz kenar boşluklarını kırpar."""
    from PIL import ImageOps as _PILImageOps
    gray = pil_image.convert("L")
    inverted = _PILImageOps.invert(gray)
    mask = inverted.point(lambda p: 255 if p > 15 else 0)
    bbox = mask.getbbox()
    if not bbox:
        return pil_image
    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - padding)
    y0 = max(0, y0 - padding)
    x1 = min(pil_image.width, x1 + padding)
    y1 = min(pil_image.height, y1 + padding)
    return pil_image.crop((x0, y0, x1, y1))


def _prep_for_ocr(pil_image, target_short_side=1600, max_scale=6.0):
    """Görüntüyü OCR için hazırlar: kenarları kırpar, agresif şekilde
    büyütür ve Autocontrast uygulayarak netleştirir.
    """
    from PIL import Image as _PILImage, ImageOps

    cropped = _autocrop_to_content(pil_image)
    w, h = cropped.size
    min_dim = max(min(w, h), 1)
    scale = min(target_short_side / min_dim, max_scale)
    scale = max(scale, 1.0)
    resized = cropped.resize(
        (max(int(w * scale), 1), max(int(h * scale), 1)),
        getattr(_PILImage, "Resampling", _PILImage).LANCZOS,
    )
    gray = resized.convert("L")
    gray = ImageOps.autocontrast(gray)

    return gray


_JUNK_TOKEN_RE = re.compile(r"^[|!\[\]{}~_\\/—–=<>-]+$")
_DATE_RE = re.compile(r"^\d{1,2}\.\d{1,2}\.\d{2,4}$")
TOTAL_ROW_LABELS = {"toplam", "genel toplam", "ara toplam", "total", "genel", "ara"}


def _get_words_from_tesseract_data(data, min_conf=10):
    """pytesseract image_to_data çıktısını kelime listesine çevirir ve
    çizgi/gürültü karakterlerini eler."""
    n = len(data["text"])
    words = []
    for idx in range(n):
        text = data["text"][idx].strip()
        try:
            conf = int(data["conf"][idx])
        except (ValueError, TypeError):
            conf = 0
        if not text or conf < min_conf:
            continue
        if _JUNK_TOKEN_RE.match(text):
            continue
        left = data["left"][idx]
        width_w = data["width"][idx]
        height_w = data["height"][idx]
        top = data["top"][idx]
        words.append({
            "x": left,
            "x2": left + width_w,
            "mid_x": left + width_w / 2,
            "top": top,
            "mid_y": top + height_w / 2,
            "height": height_w,
            "text": text,
        })
    return words


# Sayı bölgelerinde sık yapılan OCR karakter dönüşümleri
# (harf/özel-karakter → rakam karışıklığı)
_NUM_CHAR_MAP = str.maketrans({
    "O": "0", "o": "0",   # büyük/küçük O → sıfır
    "l": "1", "I": "1",   # küçük L, büyük i → bir
    "S": "5", "s": "5",   # S/s → beş (₺ değerlerinde sık)
    "$": "5",              # $ → beş (5 harfi $ olarak okunabiliyor)
    "B": "8",              # B → sekiz
    "Z": "2",              # Z → iki
    "G": "6",              # G → altı
    "T": "7",              # T → yedi (nadir)
})

# Sayı token'ı olarak yorumlanabilecek deseni tanımlar (@ ve t/T ₺ misread prefix dahil)
_LOOKS_NUMERIC_RE = re.compile(
    r"^[₺€@&tT]?[\d\-OolISBZGT$s][\d.,OolISBZGT$s]*[%₺]?$"
)

# ₺ sembolünün ayrı token olarak okunduğu yaygın OCR hataları (küçük harf de dahil)
# ₺ sembolünün Tesseract tarafından üretildiği bilinen yanlış okumalar.
# "@" eklendi: bazı font/çözünürlük kombinasyonlarında Tesseract ₺'yi @ olarak okuyabiliyor.
_LIRA_GHOST_TOKENS = {"ge", "g", "G", "a", "A", "oe", "(e", "6e", "8e", "t", "T", "t.", "T.", "@"}


def _clean_token(text):
    """Kelimenin etrafındaki OCR gürültülerini (noktalama, parantez) temizler
    ve sayısal bağlamdaki harf→rakam OCR hatalarını düzeltir."""
    t = text.strip()
    # Matematiksel + ve ' " gibi çerçeve kalıntılarını da siler
    t = t.strip("()[]{}|!\\/—–=<>-,+;'\"")

    # Sonunda nokta varsa ve sayının parçasıysa (örn 's0.') noktayı kaldır
    if t.endswith(".") and re.search(r"\d$", t[:-1]):
        t = t[:-1]

    # Sonda kalan iki nokta üst üste genellikle hücre çerçevesi artefaktıdır
    if t.endswith(":") and not re.match(r"^\d+:\d+$", t):  # saat formatı değilse
        t = t.rstrip(":")

    # Tesseract, ₺ sembolünü genelde & veya € olarak okur.
    t = re.sub(r"^[&€]", "₺", t)

    # Yüzde işaretinin harf (X veya x) olarak okunması sık görülen bir OCR hatasıdır
    if t.endswith(("X", "x")) and not re.search(r"[a-wyzA-WYZ]", t[:-1]):
        t = t[:-1] + "%"
        
    # Yüzde işaretinin font kaynaklı "96" olarak okunması durumu (Örn: 10096 -> 100%)
    if t.endswith("96") and len(t) > 2 and t[:-2].isdigit():
        t = t[:-2] + "%"
        
    # NOT: "8 → ₺" heuristiği (tablo alt çizgisi artefaktı) burada uygulanmıyor.
    # Sadece token örüntüsüne bakarak gerçek 80000, 850000 gibi yuvarlak
    # sayılardan ayırt etmek mümkün değil — sessiz veri bozulması riski çok yüksek.
    # ₺ eksikliği _parse_cell_value içindeki force_currency bayrağıyla,
    # bağlamsal bilgi (toplam satırı) kullanılarak güvenli biçimde telafi ediliyor.

    # Sayıya benzeyen token'larda harf/özel-karakter→rakam düzeltmesi yap
    if _LOOKS_NUMERIC_RE.match(t):
        prefix = ""
        suffix = ""
        core = t
        if core.startswith("₺"):
            prefix, core = "₺", core[1:]
        elif core.startswith("t") or core.startswith("T"):
            # t500.00 gibi bitişik lira kalıntılarını düzelt
            prefix, core = "₺", core[1:]
            
        if core.endswith("%"):
            suffix, core = "%", core[:-1]
        elif core.endswith("₺"):
            suffix, core = "₺", core[:-1]
            
        # Sadece rakam+ayırıcı içermesi beklenen kısımda dönüşüm yap
        core = core.translate(_NUM_CHAR_MAP)
        t = prefix + core + suffix

    return t.strip()


def _merge_lira_prefix_tokens(words):
    """Tesseract ₺ sembolünü sıklıkla 'ge', 'g', 'a' gibi ayrı bir token
    olarak okur. Bu token bir sayı tokenından hemen önce geliyorsa, iki
    token'ı '₺{sayı}' şeklinde birleştirir."""
    if len(words) < 2:
        return words
    merged = []
    i = 0
    while i < len(words):
        w = words[i]
        is_ghost = w["text"].strip() in _LIRA_GHOST_TOKENS
        if (
            is_ghost
            and i + 1 < len(words)
            and _LOOKS_NUMERIC_RE.match(words[i + 1]["text"])
        ):
            nxt = words[i + 1]
            merged_word = dict(nxt)
            merged_word["text"] = "₺" + nxt["text"]
            merged_word["x"] = w["x"]
            merged_word["mid_x"] = (w["x"] + nxt["x2"]) / 2
            merged.append(merged_word)
            i += 2
        else:
            merged.append(w)
            i += 1
    return merged

def ocr_image_to_rows(pil_image, lang="tur+eng"):
    """Taranmış/fotoğraf görüntüsünü OCR ile okuyup Excel satır ve
    sütunlarına ayırır.

    YÖNTEM: Sütun sınırları başlık satırındaki kelimelerin arasındaki 
    boşlukların orta noktası olarak belirlenir. Bu, sağa hizalı sayı 
    sütunlarında (kısa ve uzun sayılar farklı genişlikte boşluk bıraktığı için) 
    çok daha güvenilir sonuç verir."""
    gray = _prep_for_ocr(pil_image)

    try:
        data = pytesseract.image_to_data(
            gray, lang=lang, config="--psm 6", output_type=pytesseract.Output.DICT
        )
    except pytesseract.TesseractNotFoundError:
        raise RuntimeError(
            "Tesseract OCR programı bulunamadı. Bu bilgisayara ayrıca "
            "kurulması gerekiyor. README.md dosyasındaki kurulum adımlarına bakın."
        )

    words = _get_words_from_tesseract_data(data)
    for w in words:
        w["text"] = _clean_token(w["text"])
    words = [w for w in words if w["text"]]
    # ₺ sembolünün ayrı 'ge'/'g'/'a' token'ı olarak okunduğu durumları birleştir
    words = _merge_lira_prefix_tokens(words)

    if not words:
        return []

    # 1) Satır gruplarını oluştur (Y koordinatına göre)
    words_by_y = sorted(words, key=lambda w: w["mid_y"])
    avg_height = sum(w["height"] for w in words) / len(words)
    row_gap = max(avg_height * 0.5, 10)

    row_groups = []
    for w in words_by_y:
        if not row_groups or (w["mid_y"] - row_groups[-1]["y_ref"]) > row_gap:
            row_groups.append({"y_ref": w["mid_y"], "words": [w]})
        else:
            grp = row_groups[-1]
            grp["words"].append(w)
            grp["y_ref"] = sum(x["mid_y"] for x in grp["words"]) / len(grp["words"])

    table_x0 = min(w["x"] for w in words)
    table_x1 = max(w["x2"] for w in words)
    table_width = max(table_x1 - table_x0, 1)

    def _is_full_width_row(grp):
        """Bir satırın, tablonun sol ve sağ kenarına kadar uzanıp
        uzanmadığını (yani gerçek bir tablo satırı mı, yoksa ortalanmış
        bir başlık/dipnot satırı mı olduğunu) kontrol eder."""
        min_x = min(w["x"] for w in grp["words"])
        max_x2 = max(w["x2"] for w in grp["words"])
        return (
            (min_x - table_x0) < 0.15 * table_width
            and (table_x1 - max_x2) < 0.15 * table_width
            and len(grp["words"]) >= 2
        )

    full_width_rows = [g for g in row_groups if _is_full_width_row(g)]
    if not full_width_rows:
        full_width_rows = row_groups

    # 2) Sütun sınırlarını bul.
    #    Strateji: Veri satırları (hücre başına genellikle tek kelime) sütun
    #    yapısını en net şekilde ortaya koyar. gap analizi ile her satırdaki
    #    sütun sayısını hesapla, en sık tekrarlayan sayıyı (mod) bul.
    #    O satırların her sütununun merkez-X koordinatını ortala → sütun merkezleri.
    #    Ardından TÜM satırların kelimeleri (başlık dahil) bu merkezlere göre atanır.

    def _split_into_cols(row_words, gap_factor=1.0):
        rw = sorted(row_words, key=lambda w: w["x"])
        if not rw:
            return []
        avg_h = sum(w["height"] for w in rw) / len(rw)
        cols, cur = [], [rw[0]]
        for i in range(1, len(rw)):
            gap = rw[i]["x"] - rw[i-1]["x2"]
            if gap > max(10, avg_h * gap_factor):
                cols.append(cur)
                cur = [rw[i]]
            else:
                cur.append(rw[i])
        cols.append(cur)
        return cols

    row_col_info = []
    col_counts = {}
    for grp in full_width_rows:
        cols = _split_into_cols(grp["words"])
        n = len(cols)
        row_col_info.append((grp, cols, n))
        col_counts[n] = col_counts.get(n, 0) + 1

    if not col_counts:
        return []

    mode_cols = max(col_counts.items(), key=lambda x: x[1])[0]

    # Mode_cols'u sağlayan satırlar üzerinden sütun merkez-X ortalamaları
    col_center_sums = [0.0] * mode_cols
    col_center_counts = [0] * mode_cols
    for grp, cols, n in row_col_info:
        if n != mode_cols:
            continue
        for ci, col_grp in enumerate(cols):
            cx = sum(w["mid_x"] for w in col_grp) / len(col_grp)
            col_center_sums[ci] += cx
            col_center_counts[ci] += 1

    # Ayrıca her sütunun sağ kenar (max x2) ve sağ sütunun sol kenar (min x)
    # değerlerini de hesaplayarak daha kesin bir sınır bul.
    col_right_edges = [[] for _ in range(mode_cols)]   # sütunun en sağ x2 değerleri
    col_left_edges  = [[] for _ in range(mode_cols)]   # sütunun en sol x değerleri
    for grp, cols, n in row_col_info:
        if n != mode_cols:
            continue
        for ci, col_grp in enumerate(cols):
            col_right_edges[ci].append(max(w["x2"] for w in col_grp))
            col_left_edges[ci].append(min(w["x"] for w in col_grp))

    col_centers = [
        col_center_sums[ci] / col_center_counts[ci]
        for ci in range(mode_cols)
    ]

    col_boundaries = []
    for i in range(mode_cols - 1):
        if col_right_edges[i] and col_left_edges[i+1]:
            avg_right = sum(col_right_edges[i]) / len(col_right_edges[i])
            avg_left  = sum(col_left_edges[i+1]) / len(col_left_edges[i+1])
            boundary  = (avg_right + avg_left) / 2
        else:
            boundary  = (col_centers[i] + col_centers[i+1]) / 2
        col_boundaries.append(boundary)

    num_cols = mode_cols

    def get_col(x_val):
        """x_val koordinatına göre sütun indeksini döndürür."""
        for i, bound in enumerate(col_boundaries):
            if x_val < bound:
                return i
        return num_cols - 1

    # 3) "Toplam" ile başlayan satırlar OCR'da en çok hataya açık satırlardır
    #    (yoğun, küçük punto sayılar). Bu satırları izole edip, o dar bandı
    #    tekrar tek-satır modunda (psm 7) OCR'dan geçirerek doğruluğu artır.
    img_w, img_h = gray.size
    for grp in row_groups:
        lw = sorted(grp["words"], key=lambda w: w["x"])
        if not lw:
            continue
            
        # Toplam satırları için özel yeniden-OCR (sadece tam genişlikteki satırlar için)
        if _is_full_width_row(grp) and lw[0]["text"].strip().lower() in TOTAL_ROW_LABELS:
            # Tablo altındaki kalın çizgilerin OCR'ı bozmasını engellemek için
            # crop alanını kelime sınırlarına çok daha sıkı (padding=3) yapıyoruz.
            y_top = max(0, int(min(w["top"] for w in grp["words"])) - 3)
            y_bot = min(img_h, int(max(w["top"] + w["height"] for w in grp["words"])) + 3)
            try:
                crop = gray.crop((0, y_top, img_w, y_bot))
                data2 = pytesseract.image_to_data(
                    crop, lang=lang, config="--psm 7", output_type=pytesseract.Output.DICT
                )
                new_words = _get_words_from_tesseract_data(data2)
                for w in new_words:
                    w["text"] = _clean_token(w["text"])
                new_words = [w for w in new_words if w["text"]]
                if len(new_words) >= len(lw):
                    grp["words"] = new_words
            except Exception:
                pass  # re-OCR başarısız olursa orijinal sonuca sadık kal


    final_rows = []
    for grp in row_groups:
        lw = sorted(grp["words"], key=lambda w: w["x"])
        if not _is_full_width_row(grp):
            merged = " ".join(w["text"] for w in lw).strip()
            if merged:
                final_rows.append([merged])
            continue

        # Normal veri satırları ve başlıklar: kelimeyi sütun sınırlarına göre ata.
        col_words = {}
        for wd in lw:
            ci = get_col(wd["mid_x"])
            col_words.setdefault(ci, []).append(wd["text"])
        row_vec = [" ".join(col_words.get(i, [])).strip() for i in range(num_cols)]
        if any(cell.strip() for cell in row_vec):
            final_rows.append(row_vec)

    # 5) Hayalet sütunları (sadece başlığı olup verisi olmayanları) temizle
    #    Eğer bir sütunun altında veri yoksa, o başlık muhtemelen yanındaki 
    #    başlığın devamıdır (örn. "Satış" ve "Temsilcisi"). Bu kelimeyi en yakın
    #    dolu sütunun başlığına ekle ve boş sütunu sil.
    if len(final_rows) > 1:
        empty_cols = []
        for ci in range(num_cols):
            is_empty = True
            for r in final_rows[1:]:
                if ci < len(r) and r[ci].strip() != "":
                    is_empty = False
                    break
            if is_empty:
                empty_cols.append(ci)
                
        if empty_cols:
            for ci in empty_cols:
                left_ci = ci - 1
                while left_ci in empty_cols and left_ci >= 0:
                    left_ci -= 1
                    
                right_ci = ci + 1
                while right_ci in empty_cols and right_ci < num_cols:
                    right_ci += 1
                    
                target_ci = None
                if left_ci >= 0 and right_ci < num_cols:
                    dist_left = col_centers[ci] - col_centers[left_ci]
                    dist_right = col_centers[right_ci] - col_centers[ci]
                    target_ci = left_ci if dist_left < dist_right else right_ci
                elif left_ci >= 0:
                    target_ci = left_ci
                elif right_ci < num_cols:
                    target_ci = right_ci
                    
                if target_ci is not None and final_rows[0][ci].strip():
                    if target_ci < ci:
                        final_rows[0][target_ci] += " " + final_rows[0][ci].strip()
                    else:
                        final_rows[0][target_ci] = final_rows[0][ci].strip() + " " + final_rows[0][target_ci]
                        
            cleaned_rows = []
            for r in final_rows:
                cleaned_rows.append([cell for i, cell in enumerate(r) if i not in empty_cols])
            final_rows = cleaned_rows

    return final_rows


def process_image_file(path, logger):
    from PIL import Image

    logger("  Görüntü açılıyor ve OCR uygulanıyor...")
    img = Image.open(path)
    rows = ocr_image_to_rows(img)
    return {"Sayfa1": rows}


# ----------------------------------------------------------------------
# WORD (.docx) ISLEME
# ----------------------------------------------------------------------

def process_docx(path, logger):
    import docx

    logger("  Word belgesi okunuyor...")
    document = docx.Document(path)
    sheets = {}

    if document.tables:
        for i, table in enumerate(document.tables, start=1):
            rows = []
            for row in table.rows:
                rows.append([cell.text for cell in row.cells])
            sheets[f"Tablo{i}"] = rows

    paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
    if paragraphs:
        sheets["Metin"] = [[p] for p in paragraphs]

    if not sheets:
        sheets["Sayfa1"] = [["(Belgede içerik bulunamadı)"]]

    return sheets


# ----------------------------------------------------------------------
# EXCEL YAZMA
# ----------------------------------------------------------------------

def _parse_cell_value(val_str, force_currency=False):
    """Metin içindeki sayıyı, yüzdeyi veya para birimini algılayıp uygun tipe ve Excel formatına çevirir."""
    if not isinstance(val_str, str):
        return val_str, None
        
    t = val_str.strip()
    if not t:
        return t, None

    # Tesseract hücre içindeki ₺, t kalıntılarını veya % kalıntılarını bulabilir.
    # Bu sembolleri baştan küresel olarak ayıklayıp sadece sayıyı parse etmeye odaklanıyoruz.
    is_percent = False
    if "%" in t:
        is_percent = True
        t = t.replace("%", "").strip()

    is_currency = False
    
    # ₺ sembolü veya Tesseract'ın ₺ yerine ürettiği t/T harfleri tek başına 
    # veya sayının yanında kalmış olabilir.
    lower_t = t.lower()
    has_lira_ghost = lower_t.startswith("t ") or lower_t.endswith(" t") or lower_t == "t"
    # Bitişik t harfleri için (örn: t500 veya 500t)
    if not has_lira_ghost and len(t) > 1:
        if (lower_t.startswith("t") and lower_t[1].isdigit()) or \
           (lower_t.endswith("t") and lower_t[-2].isdigit()):
            has_lira_ghost = True

    if "₺" in t or "€" in t or "$" in t or has_lira_ghost:
        is_currency = True
        t = t.replace("₺", "").replace("€", "").replace("$", "").strip()
        
        # Baştaki t kalıntılarını temizle (Örn: "t 500,00" -> "500,00")
        if t.lower().startswith("t "):
            t = t[2:].strip()
        elif t.lower().startswith("t") and len(t) > 1 and t[1].isdigit():
            t = t[1:].strip()
            
        # Sondaki t kalıntılarını temizle (Örn: "52500 t" -> "52500")
        if t.lower().endswith(" t"):
            t = t[:-2].strip()
        elif t.lower().endswith("t") and len(t) > 1 and t[-2].isdigit():
            t = t[:-1].strip()
            
    if force_currency and not is_percent:
        is_currency = True
            
    # Sadece sayı kontrolü (Örn: 1.250,50 veya 150.50 veya 1,250)
    # Tarihleri (15.03.2009) yanlışlıkla sayıya çevirmemek için regex kontrolü
    if not _DATE_RE.match(t) and re.match(r"^-?\d[\d.,]*$", t):
        last_comma = t.rfind(",")
        last_dot = t.rfind(".")

        if last_comma > last_dot:
            # Virgül son ayırıcı — Türkçe ondalık formatı: 1.250,50 veya 150,50
            frac_len = len(t) - last_comma - 1  # virgülden sonraki basamak sayısı
            if last_dot == -1 and frac_len != 2 and len(t) - last_comma == 4 and t.count(",") == 1:
                # 1,250 → binlik ayırıcı (İngilizce)
                clean_str = t.replace(",", "")
            elif last_dot == -1 and t.count(",") > 1:
                # 1,250,000 → binlik ayırıcı
                clean_str = t.replace(",", "")
            else:
                # 150,50 veya 1.250,50 → Türkçe ondalık
                clean_str = t.replace(".", "").replace(",", ".")
        elif last_dot > last_comma:
            # Nokta son ayırıcı
            frac_len = len(t) - last_dot - 1
            if last_comma == -1 and frac_len != 2 and len(t) - last_dot == 4 and t.count(".") == 1:
                # 1.250 → Türkçe binlik ayırıcı
                clean_str = t.replace(".", "")
            elif last_comma == -1 and t.count(".") > 1:
                # 1.250.000 → binlik
                clean_str = t.replace(".", "")
            else:
                # 1,250.50 → İngilizce ondalık
                clean_str = t.replace(",", "")
        else:
            clean_str = t

        try:
            val = float(clean_str)
            
            # OCR virgülü okuyamamışsa (Örn: 150,00 -> 15000) ve orijinal metinde 
            # hiç ayırıcı yoksa, sayıyı 100'e bölerek kuruş kısmını kurtar.
            if is_currency and last_comma == -1 and last_dot == -1 and val >= 100 and val % 100 == 0:
                val = val / 100.0
            
            # Format belirleme
            if is_percent:
                return val / 100.0, "0.00%"
                
            fmt = None
            if is_currency:
                fmt = "#,##0.00 ₺"
            elif not val.is_integer():
                fmt = "#,##0.00"

            if val.is_integer() and not is_currency:
                # Eğer OCR metninde açıkça .00 veya ,00 varsa, tam sayı olsa bile ondalık göster
                if re.search(r"[,.]00$", t):
                    return val, "#,##0.00"
                return int(val), fmt
            else:
                return val, fmt
        except ValueError:
            pass

    # Sayı olarak çevrilemediyse orijinal string'i iade et 
    # (val_str.strip() kullanıyoruz ki ₺ gibi ayıkladığımız semboller kaybolmasın)
    return val_str.strip(), None


def write_excel(sheets, out_path):
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)

    for sheet_name, rows in sheets.items():
        safe_name = sheet_name[:31] if sheet_name else "Sayfa"
        ws = wb.create_sheet(title=safe_name)
        for row_idx, row_data in enumerate(rows):
            is_total_row = False
            if row_data and isinstance(row_data[0], str):
                is_total_row = row_data[0].strip().lower() in ["toplam", "total"]

            parsed_row = []
            formats = []
            for c_idx, cell_val in enumerate(row_data, start=1):
                val, fmt = _parse_cell_value(cell_val, force_currency=is_total_row)
                parsed_row.append(val)
                formats.append(fmt)
                
            ws.append(parsed_row)
            
            # Son eklenen satırdaki formatları ayarla
            current_row_idx = ws.max_row
            for col_idx, fmt in enumerate(formats, start=1):
                if fmt:
                    ws.cell(row=current_row_idx, column=col_idx).number_format = fmt
                    
        for col_cells in ws.columns:
            max_len = 0
            col_letter = None
            for cell in col_cells:
                col_letter = cell.column_letter
                val = str(cell.value) if cell.value is not None else ""
                max_len = max(max_len, len(val))
            if col_letter:
                ws.column_dimensions[col_letter].width = min(max(max_len + 2, 10), 60)

    wb.save(out_path)


# ----------------------------------------------------------------------
# ANA DONUSTURME MANTIGI
# ----------------------------------------------------------------------

SUPPORTED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".docx"}


def extract_file_data(input_path, logger):
    """Dosyayı okur ve dictionary (sheets) olarak döndürür. (Kaydetme yapmaz)"""
    ext = Path(input_path).suffix.lower()

    if ext == ".pdf":
        logger("PDF türü belirleniyor (yazı katmanı var mı?)...")
        if pdf_has_text_layer(input_path):
            logger("  Normal (yazı katmanlı) PDF olarak işlenecek.")
            sheets = extract_tables_from_pdf(input_path, logger)
        else:
            logger("  Taranmış/görüntü PDF olarak algılandı, OCR uygulanacak.")
            sheets = ocr_pdf(input_path, logger)
    elif ext in {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}:
        sheets = process_image_file(input_path, logger)
    elif ext == ".docx":
        sheets = process_docx(input_path, logger)
    else:
        raise RuntimeError(f"Desteklenmeyen dosya türü: {ext}")
        
    return sheets

def convert_file(input_path, output_path, logger):
    """Arka plan/headless kullanım için geriye dönük uyumluluk fonsiyonu."""
    sheets = extract_file_data(input_path, logger)
    logger("Excel dosyası yazılıyor...")
    write_excel(sheets, output_path)
    logger(f"Bitti! Kaydedildi: {output_path}")


