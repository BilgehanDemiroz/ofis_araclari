#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/pdf_to_image.py — PDF sayfalarını PNG/JPG olarak dışa aktarır."""

import os
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file, pick_directory


class PdfToImageFrame(BaseToolFrame):
    title = "PDF -> Resim"
    description = "Bir PDF'in her sayfasını ayrı bir PNG veya JPG dosyası olarak kaydeder."

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.dpi = tk.StringVar(value="200")
        self.fmt = tk.StringVar(value="png")

        ttk.Label(self.body, text="Kaynak PDF:").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=55).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı klasörü:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_dir, width=55).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=lambda: pick_directory(self.output_dir)).grid(row=3, column=1, padx=6)

        opts = ttk.Frame(self.body)
        opts.grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(opts, text="Format:").pack(side="left")
        ttk.Combobox(opts, textvariable=self.fmt, values=["png", "jpg"], width=6, state="readonly").pack(side="left", padx=(4, 16))
        ttk.Label(opts, text="Çözünürlük (DPI):").pack(side="left")
        ttk.Combobox(opts, textvariable=self.dpi, values=["100", "150", "200", "300", "400"], width=6).pack(side="left", padx=4)

        self.body.columnconfigure(0, weight=1)

    def _choose_input(self):
        pick_open_file(self.input_path, filetypes=[("PDF dosyası", "*.pdf")], title="PDF seç")

    def validate(self):
        in_path = self.input_path.get().strip()
        if not in_path or not os.path.isfile(in_path):
            messagebox.showerror("Hata", "Lütfen geçerli bir PDF dosyası seçin.")
            return False
        if not self.output_dir.get().strip():
            messagebox.showerror("Hata", "Lütfen çıktı klasörünü seçin.")
            return False
        try:
            int(self.dpi.get().strip())
        except ValueError:
            messagebox.showerror("Hata", "DPI bir sayı olmalı.")
            return False
        return True

    def run_task(self):
        from pdf2image import convert_from_path

        in_path = self.input_path.get().strip()
        out_dir = self.output_dir.get().strip()
        os.makedirs(out_dir, exist_ok=True)
        base_name = Path(in_path).stem
        dpi = int(self.dpi.get().strip())
        fmt = self.fmt.get()
        pil_fmt = "JPEG" if fmt == "jpg" else "PNG"

        try:
            images = convert_from_path(in_path, dpi=dpi)
        except Exception as e:
            raise RuntimeError(
                "PDF resme çevrilemedi. 'poppler' kurulu olmayabilir. "
                f"README.md dosyasına bakın.\nAyrıntı: {e}"
            )

        self.log(f"{len(images)} sayfa bulundu, {dpi} DPI'da dışa aktarılıyor...")
        for i, img in enumerate(images, start=1):
            out_path = os.path.join(out_dir, f"{base_name}_sayfa_{i}.{fmt}")
            if pil_fmt == "JPEG":
                img.convert("RGB").save(out_path, pil_fmt, quality=95)
            else:
                img.save(out_path, pil_fmt)
            self.log(f"Yazıldı: {os.path.basename(out_path)}")

        self.log(f"Bitti! Dosyalar şu klasöre kaydedildi: {out_dir}")
