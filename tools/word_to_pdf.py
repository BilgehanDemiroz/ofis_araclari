#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/word_to_pdf.py — Word (.docx/.doc) dosyasını LibreOffice headless ile PDF'e çevirir."""

import os
import shutil
import subprocess
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file, check_external_tool

LIBREOFFICE_CANDIDATES = [
    "soffice", "soffice.exe", "libreoffice",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
]


class WordToPdfFrame(BaseToolFrame):
    title = "Word -> PDF"
    description = (
        "Bir Word belgesini (.docx/.doc) PDF'e çevirir. Bu araç, arka planda kurulu olan "
        "LibreOffice programını kullanır — bilgisayarınızda LibreOffice kurulu olmalıdır "
        "(README.md'ye bakın)."
    )

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_dir = tk.StringVar()

        ttk.Label(self.body, text="Kaynak Word belgesi (.docx / .doc):").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=55).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı klasörü:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_dir, width=55).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_output_dir).grid(row=3, column=1, padx=6)

        self.status_label = ttk.Label(self.body, text="", foreground="#a05a00")
        self.status_label.grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self._check_libreoffice()

        self.body.columnconfigure(0, weight=1)

    def _check_libreoffice(self):
        found = check_external_tool(LIBREOFFICE_CANDIDATES)
        if not found:
            self.status_label.configure(
                text="⚠ LibreOffice bulunamadı. Bu aracı kullanmak için LibreOffice kurmanız gerekiyor "
                     "(README.md → Kurulum)."
            )
        self._soffice_path = found

    def _choose_input(self):
        path = pick_open_file(
            self.input_path, filetypes=[("Word belgesi", "*.docx *.doc"), ("Tüm dosyalar", "*.*")],
            title="PDF'e çevrilecek Word belgesini seç",
        )
        if path and not self.output_dir.get():
            self.output_dir.set(str(Path(path).parent))

    def _choose_output_dir(self):
        path = filedialog.askdirectory(title="PDF nereye kaydedilsin?")
        if path:
            self.output_dir.set(path)

    def validate(self):
        in_path = self.input_path.get().strip()
        if not in_path or not os.path.isfile(in_path):
            messagebox.showerror("Hata", "Lütfen geçerli bir Word dosyası seçin.")
            return False
        if not self.output_dir.get().strip():
            messagebox.showerror("Hata", "Lütfen çıktı klasörünü seçin.")
            return False
        if not self._soffice_path:
            messagebox.showerror(
                "Hata",
                "LibreOffice bulunamadı. Bu özelliği kullanmak için önce LibreOffice kurmalısınız "
                "(README.md dosyasındaki kurulum adımlarına bakın).",
            )
            return False
        return True

    def run_task(self):
        in_path = self.input_path.get().strip()
        out_dir = self.output_dir.get().strip()
        os.makedirs(out_dir, exist_ok=True)

        self.log("LibreOffice ile dönüştürülüyor (bu birkaç saniye sürebilir)...")
        result = subprocess.run(
            [self._soffice_path, "--headless", "--norestore", "--convert-to", "pdf", "--outdir", out_dir, in_path],
            capture_output=True, text=True, timeout=180,
        )
        self.log(result.stdout.strip())
        if result.returncode != 0:
            raise RuntimeError(f"LibreOffice dönüştürme hatası:\n{result.stderr.strip()}")

        out_path = os.path.join(out_dir, Path(in_path).stem + ".pdf")
        if not os.path.isfile(out_path):
            raise RuntimeError("Dönüştürme tamamlandı görünüyor ama çıktı dosyası bulunamadı.")

        self.log(f"Bitti! Kaydedildi: {out_path}")
