#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/watermark.py — PDF sayfalarına metin filigranı ekler."""

import io
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file

# ReportLab'ın standart Base14 fontları (Helvetica-Bold dahil) WinAnsiEncoding
# kullanır ve İ, ş, Ş, ğ, Ğ, ı gibi Türkçe'ye özgü karakterleri İÇERMEZ — bu
# karakterler sessizce kaybolur veya yanlış glif olarak çıkar (hata vermez).
# Bunu önlemek için, bulunabilirse Unicode destekli bir TTF font (DejaVu Sans
# / Arial) kaydedip onu kullanıyoruz; hiçbiri yoksa eski davranışa (Helvetica)
# düşüyoruz ve kullanıcıyı log'da uyarıyoruz.
_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/Library/Fonts/Arial.ttf",
]

_font_check_done = False
_registered_font_name = None  # bulunduysa "WatermarkFont", aranıp bulunamadıysa None


def _register_unicode_font():
    """Türkçe karakterleri destekleyen bir TTF font kaydeder ve adını döndürür.
    Uygun bir font bulunamazsa None döner (çağıran, Helvetica-Bold'a düşer).
    Sonuç modül seviyesinde önbelleğe alınır; her seferinde diskte yeniden aranmaz."""
    global _font_check_done, _registered_font_name
    if _font_check_done:
        return _registered_font_name

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for path in _FONT_CANDIDATES:
        if os.path.isfile(path):
            try:
                pdfmetrics.registerFont(TTFont("WatermarkFont", path))
                _registered_font_name = "WatermarkFont"
                break
            except Exception:
                continue

    _font_check_done = True
    return _registered_font_name


class WatermarkFrame(BaseToolFrame):
    title = "Filigran Ekle"
    description = "Bir PDF'in tüm sayfalarına, çapraz ve yarı saydam metin filigranı ekler (örn. 'GİZLİ', 'TASLAK')."

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.text = tk.StringVar(value="TASLAK")
        self.font_size = tk.StringVar(value="60")
        self.opacity = tk.StringVar(value="0.3")
        self.color = tk.StringVar(value="#FF0000")

        ttk.Label(self.body, text="Kaynak PDF:").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=55).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı PDF:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_path, width=55).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Kaydet konumu...", command=self._choose_output).grid(row=3, column=1, padx=6)

        opts = ttk.Frame(self.body)
        opts.grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(opts, text="Filigran metni:").grid(row=0, column=0, sticky="w")
        ttk.Entry(opts, textvariable=self.text, width=20).grid(row=0, column=1, padx=6)
        ttk.Label(opts, text="Yazı boyutu:").grid(row=0, column=2, sticky="w", padx=(12, 0))
        ttk.Entry(opts, textvariable=self.font_size, width=6).grid(row=0, column=3, padx=6)
        ttk.Label(opts, text="Saydamlık (0-1):").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(opts, textvariable=self.opacity, width=6).grid(row=1, column=1, sticky="w", padx=6, pady=(6, 0))
        ttk.Label(opts, text="Renk (HEX):").grid(row=1, column=2, sticky="w", padx=(12, 0), pady=(6, 0))
        ttk.Entry(opts, textvariable=self.color, width=10).grid(row=1, column=3, padx=6, pady=(6, 0))

        self.body.columnconfigure(0, weight=1)

    def _choose_input(self):
        pick_open_file(self.input_path, filetypes=[("PDF dosyası", "*.pdf")], title="Filigran eklenecek PDF'i seç")

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Filigranlı PDF'i nereye kaydedeyim?", defaultextension=".pdf", filetypes=[("PDF dosyası", "*.pdf")]
        )
        if path:
            self.output_path.set(path)

    def validate(self):
        in_path = self.input_path.get().strip()
        if not in_path or not os.path.isfile(in_path):
            messagebox.showerror("Hata", "Lütfen geçerli bir PDF dosyası seçin.")
            return False
        if not self.output_path.get().strip():
            messagebox.showerror("Hata", "Lütfen çıktı dosyasının konumunu belirtin.")
            return False
        if not self.text.get().strip():
            messagebox.showerror("Hata", "Filigran metni boş olamaz.")
            return False
        try:
            float(self.opacity.get().strip())
            int(self.font_size.get().strip())
        except ValueError:
            messagebox.showerror("Hata", "Yazı boyutu ve saydamlık sayısal olmalı.")
            return False
        color = self.color.get().strip()
        if not (color.startswith("#") and len(color) == 7):
            messagebox.showerror("Hata", "Renk #RRGGBB formatında olmalı (örn. #FF0000).")
            return False
        return True

    @staticmethod
    def _hex_to_rgb01(hex_color):
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16) / 255.0
        g = int(hex_color[2:4], 16) / 255.0
        b = int(hex_color[4:6], 16) / 255.0
        return r, g, b

    def _build_overlay_page(self, page_w, page_h, text, font_name, font_size, r, g, b, opacity):
        """Verilen sayfa boyutu için tek sayfalık bir filigran PDF'i oluşturur
        ve pypdf sayfası olarak döndürür."""
        from pypdf import PdfReader
        from reportlab.pdfgen import canvas
        from reportlab.lib.colors import Color

        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(page_w, page_h))
        c.saveState()
        c.setFillColor(Color(r, g, b, alpha=opacity))
        c.setFont(font_name, font_size)
        c.translate(page_w / 2, page_h / 2)
        c.rotate(45)
        c.drawCentredString(0, 0, text)
        c.restoreState()
        c.save()
        buf.seek(0)
        return PdfReader(buf).pages[0]

    def run_task(self):
        from pypdf import PdfReader, PdfWriter

        in_path = self.input_path.get().strip()
        out_path = self.output_path.get().strip()
        text = self.text.get().strip()
        font_size = int(self.font_size.get().strip())
        opacity = max(0.0, min(1.0, float(self.opacity.get().strip())))
        r, g, b = self._hex_to_rgb01(self.color.get().strip())

        font_name = _register_unicode_font()
        if font_name is None:
            font_name = "Helvetica-Bold"
            self.log(
                "UYARI: Unicode font bulunamadı, standart Helvetica kullanılacak. "
                "Metninizde İ, ş, Ş, ğ, Ğ, ı gibi Türkçe karakterler varsa bunlar "
                "PDF'te eksik/hatalı görünebilir."
            )

        reader = PdfReader(in_path)
        n = len(reader.pages)

        # Aynı boyuttaki sayfalar için filigranı tekrar tekrar oluşturmamak
        # üzere boyuta göre önbellekliyoruz (farklı boyutlu sayfalar -- örn.
        # yatay eklenmiş bir sayfa -- doğru overlay'i alır).
        overlay_cache = {}

        writer = PdfWriter()
        for i, page in enumerate(reader.pages, start=1):
            page_w = float(page.mediabox.width)
            page_h = float(page.mediabox.height)
            size_key = (round(page_w, 1), round(page_h, 1))

            if size_key not in overlay_cache:
                self.log(f"Filigran şablonu oluşturuluyor ({page_w:.0f}x{page_h:.0f})...")
                overlay_cache[size_key] = self._build_overlay_page(
                    page_w, page_h, text, font_name, font_size, r, g, b, opacity
                )

            self.log(f"Filigran ekleniyor: sayfa {i}/{n}")
            page.merge_page(overlay_cache[size_key])
            writer.add_page(page)

        with open(out_path, "wb") as f:
            writer.write(f)
        self.log(f"Bitti! Kaydedildi: {out_path}")
