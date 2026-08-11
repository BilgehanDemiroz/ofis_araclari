#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/pdf_split.py — PDF'i sayfa sayfa veya belirtilen aralıklara böler."""

import os
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file, pick_directory


class PdfSplitFrame(BaseToolFrame):
    title = "PDF Böl"
    description = (
        "Bir PDF'i her sayfa ayrı bir dosya olacak şekilde böler, ya da "
        "belirttiğiniz sayfa aralığına göre (örn. 1-3,5,7-9) ayrı PDF'ler çıkarır."
    )

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.mode = tk.StringVar(value="each")
        self.ranges = tk.StringVar()

        ttk.Label(self.body, text="Bölünecek PDF:").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=55).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı klasörü:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_dir, width=55).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=lambda: pick_directory(self.output_dir)).grid(row=3, column=1, padx=6)

        opt_frame = ttk.Frame(self.body)
        opt_frame.grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Radiobutton(opt_frame, text="Her sayfayı ayrı dosya yap", variable=self.mode, value="each").pack(anchor="w")
        range_row = ttk.Frame(opt_frame)
        range_row.pack(anchor="w", fill="x")
        ttk.Radiobutton(range_row, text="Sayfa aralıkları:", variable=self.mode, value="ranges").pack(side="left")
        ttk.Entry(range_row, textvariable=self.ranges, width=30).pack(side="left", padx=6)
        ttk.Label(opt_frame, text="Örn: 1-3,5,7-9  (her aralık ayrı bir PDF olur)", foreground="#666").pack(anchor="w")

        self.body.columnconfigure(0, weight=1)

    def _choose_input(self):
        pick_open_file(self.input_path, filetypes=[("PDF dosyası", "*.pdf")], title="Bölünecek PDF'i seç")

    def _parse_ranges(self, text, max_page):
        """'1-3,5,7-9' -> [(0,2),(4,4),(6,8)] (0-indeksli, dahil)"""
        result = []
        for part in text.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                start, end = int(a) - 1, int(b) - 1
            else:
                start = end = int(part) - 1
            if start < 0 or end >= max_page or start > end:
                raise ValueError(f"Geçersiz sayfa aralığı: '{part}' (PDF'te {max_page} sayfa var)")
            result.append((start, end))
        if not result:
            raise ValueError("En az bir sayfa aralığı girin.")
        return result

    def validate(self):
        in_path = self.input_path.get().strip()
        if not in_path or not os.path.isfile(in_path):
            messagebox.showerror("Hata", "Lütfen geçerli bir PDF dosyası seçin.")
            return False
        if not self.output_dir.get().strip():
            messagebox.showerror("Hata", "Lütfen çıktı klasörünü seçin.")
            return False
        if self.mode.get() == "ranges" and not self.ranges.get().strip():
            messagebox.showerror("Hata", "Sayfa aralığı girin (örn. 1-3,5,7-9).")
            return False
        return True

    def run_task(self):
        from pypdf import PdfReader, PdfWriter

        in_path = self.input_path.get().strip()
        out_dir = self.output_dir.get().strip()
        os.makedirs(out_dir, exist_ok=True)
        base_name = Path(in_path).stem

        reader = PdfReader(in_path)
        n = len(reader.pages)
        self.log(f"PDF açıldı: {n} sayfa")

        if self.mode.get() == "each":
            for i in range(n):
                writer = PdfWriter()
                writer.add_page(reader.pages[i])
                out_path = os.path.join(out_dir, f"{base_name}_sayfa_{i + 1}.pdf")
                with open(out_path, "wb") as f:
                    writer.write(f)
                self.log(f"Yazıldı: {os.path.basename(out_path)}")
        else:
            ranges = self._parse_ranges(self.ranges.get().strip(), n)
            for idx, (start, end) in enumerate(ranges, start=1):
                writer = PdfWriter()
                for p in range(start, end + 1):
                    writer.add_page(reader.pages[p])
                label = f"{start + 1}-{end + 1}" if end > start else f"{start + 1}"
                out_path = os.path.join(out_dir, f"{base_name}_sayfa_{label}.pdf")
                with open(out_path, "wb") as f:
                    writer.write(f)
                self.log(f"Yazıldı: {os.path.basename(out_path)}")

        self.log(f"Bitti! Dosyalar şu klasöre kaydedildi: {out_dir}")
