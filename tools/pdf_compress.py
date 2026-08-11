#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/pdf_compress.py — Ghostscript ile PDF dosya boyutunu küçültür."""

import os
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file, check_external_tool

GHOSTSCRIPT_CANDIDATES = ["gs", "gswin64c", "gswin64c.exe", "gswin32c", "gswin32c.exe"]

QUALITY_PRESETS = {
    "Ekran (en küçük dosya, düşük kalite)": "/screen",
    "Ebook (orta kalite, önerilen)": "/ebook",
    "Yazıcı (yüksek kalite)": "/printer",
    "Prepress (en yüksek kalite, en büyük dosya)": "/prepress",
}


class PdfCompressFrame(BaseToolFrame):
    title = "PDF Sıkıştır"
    description = (
        "Bir PDF'in dosya boyutunu, içindeki görüntüleri yeniden sıkıştırarak küçültür. "
        "Bu araç, arka planda kurulu olan Ghostscript programını kullanır (README.md → Kurulum)."
    )

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.quality = tk.StringVar(value="Ebook (orta kalite, önerilen)")

        ttk.Label(self.body, text="Kaynak PDF:").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=55).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı PDF:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_path, width=55).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Kaydet konumu...", command=self._choose_output).grid(row=3, column=1, padx=6)

        ttk.Label(self.body, text="Sıkıştırma kalitesi:").grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Combobox(
            self.body, textvariable=self.quality, values=list(QUALITY_PRESETS.keys()), width=45, state="readonly"
        ).grid(row=5, column=0, columnspan=2, sticky="w")

        self.status_label = ttk.Label(self.body, text="", foreground="#a05a00")
        self.status_label.grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self._check_ghostscript()

        self.body.columnconfigure(0, weight=1)

    def _check_ghostscript(self):
        found = check_external_tool(GHOSTSCRIPT_CANDIDATES)
        if not found:
            self.status_label.configure(
                text="⚠ Ghostscript bulunamadı. Bu aracı kullanmak için Ghostscript kurmanız gerekiyor "
                     "(README.md → Kurulum)."
            )
        self._gs_path = found

    def _choose_input(self):
        path = pick_open_file(self.input_path, filetypes=[("PDF dosyası", "*.pdf")], title="Sıkıştırılacak PDF'i seç")
        if path and not self.output_path.get():
            self.output_path.set(str(Path(path).with_name(Path(path).stem + "_sikistirilmis.pdf")))

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Sıkıştırılmış PDF'i nereye kaydedeyim?", defaultextension=".pdf", filetypes=[("PDF dosyası", "*.pdf")]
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
        if not self._gs_path:
            messagebox.showerror(
                "Hata",
                "Ghostscript bulunamadı. Bu özelliği kullanmak için önce Ghostscript kurmalısınız "
                "(README.md dosyasındaki kurulum adımlarına bakın).",
            )
            return False
        return True

    def run_task(self):
        import subprocess

        in_path = self.input_path.get().strip()
        out_path = self.output_path.get().strip()
        preset = QUALITY_PRESETS[self.quality.get()]

        before_size = os.path.getsize(in_path)
        self.log(f"Orijinal boyut: {before_size / 1024 / 1024:.2f} MB")
        self.log("Ghostscript ile sıkıştırılıyor...")

        result = subprocess.run(
            [
                self._gs_path, "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
                f"-dPDFSETTINGS={preset}", "-dNOPAUSE", "-dBATCH", "-dQUIET",
                f"-sOutputFile={out_path}", in_path,
            ],
            capture_output=True, text=True, timeout=300,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Ghostscript hatası:\n{result.stderr.strip()}")

        after_size = os.path.getsize(out_path)
        pct = (1 - after_size / before_size) * 100 if before_size else 0
        self.log(f"Yeni boyut: {after_size / 1024 / 1024:.2f} MB  ({pct:.0f}% küçültüldü)")
        self.log(f"Bitti! Kaydedildi: {out_path}")
