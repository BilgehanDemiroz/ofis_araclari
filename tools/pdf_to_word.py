#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/pdf_to_word.py — Metin katmanlı PDF'leri pdf2docx ile düzenlenebilir Word'e çevirir."""

import os
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file


class PdfToWordFrame(BaseToolFrame):
    title = "PDF -> Word"
    description = (
        "Metin katmanlı (taranmamış) bir PDF'i düzenlenebilir Word (.docx) belgesine çevirir. "
        "Taranmış/görüntü PDF'ler için bu araç yerine 'Dosya -> Excel' aracındaki OCR akışını kullanın."
    )

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()

        ttk.Label(self.body, text="Kaynak PDF:").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=55).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı Word dosyası:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_path, width=55).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Kaydet konumu...", command=self._choose_output).grid(row=3, column=1, padx=6)

        self.body.columnconfigure(0, weight=1)

    def _choose_input(self):
        path = pick_open_file(self.input_path, filetypes=[("PDF dosyası", "*.pdf")], title="PDF seç")
        if path and not self.output_path.get():
            self.output_path.set(str(Path(path).with_suffix(".docx")))

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Word dosyasını nereye kaydedeyim?", defaultextension=".docx",
            filetypes=[("Word belgesi", "*.docx")],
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
        return True

    def run_task(self):
        from pdf2docx import Converter

        in_path = self.input_path.get().strip()
        out_path = self.output_path.get().strip()

        self.log("PDF -> Word dönüştürülüyor (yapı, tablo ve paragraflar korunmaya çalışılır)...")
        cv = Converter(in_path)
        try:
            cv.convert(out_path)
        finally:
            cv.close()
        self.log(f"Bitti! Kaydedildi: {out_path}")
        self.log(
            "Not: Taranmış/görüntü tabanlı PDF'lerde bu yöntem metni tanıyamaz; "
            "böyle dosyalar için OCR gerekir."
        )
