#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/pdf_merge.py — Birden fazla PDF'i tek dosyada birleştirir."""

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame


class PdfMergeFrame(BaseToolFrame):
    title = "PDF Birleştir"
    description = "Birden fazla PDF dosyasını, aşağıdaki sırayla, tek bir PDF'te birleştirir."

    def build_ui(self):
        self.output_path = tk.StringVar()

        ttk.Label(self.body, text="Birleştirilecek PDF'ler (sıra önemli):").grid(row=0, column=0, columnspan=3, sticky="w")

        list_frame = ttk.Frame(self.body)
        list_frame.grid(row=1, column=0, columnspan=3, sticky="we", pady=(4, 4))
        self.listbox = tk.Listbox(list_frame, height=8, selectmode=tk.EXTENDED)
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")

        btns = ttk.Frame(self.body)
        btns.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Button(btns, text="Dosya Ekle...", command=self._add_files).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="Seçileni Kaldır", command=self._remove_selected).pack(side="left", padx=6)
        ttk.Button(btns, text="Yukarı Taşı", command=lambda: self._move(-1)).pack(side="left", padx=6)
        ttk.Button(btns, text="Aşağı Taşı", command=lambda: self._move(1)).pack(side="left", padx=6)
        ttk.Button(btns, text="Listeyi Temizle", command=lambda: self.listbox.delete(0, tk.END)).pack(side="left", padx=6)

        ttk.Label(self.body, text="Çıktı PDF dosyası:").grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Entry(self.body, textvariable=self.output_path, width=60).grid(row=4, column=0, columnspan=2, sticky="we")
        ttk.Button(self.body, text="Kaydet konumu...", command=self._choose_output).grid(row=4, column=2, padx=6)
        self.body.columnconfigure(0, weight=1)
        self.body.columnconfigure(1, weight=1)

    def _add_files(self):
        paths = filedialog.askopenfilenames(title="PDF dosyaları seç", filetypes=[("PDF dosyası", "*.pdf")])
        for p in paths:
            self.listbox.insert(tk.END, p)

    def _remove_selected(self):
        for idx in reversed(self.listbox.curselection()):
            self.listbox.delete(idx)

    def _move(self, direction):
        sel = list(self.listbox.curselection())
        if not sel:
            return
        indices = sel if direction < 0 else list(reversed(sel))
        for idx in indices:
            new_idx = idx + direction
            if 0 <= new_idx < self.listbox.size():
                text = self.listbox.get(idx)
                self.listbox.delete(idx)
                self.listbox.insert(new_idx, text)
                self.listbox.selection_set(new_idx)

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Birleştirilmiş PDF'i nereye kaydedeyim?", defaultextension=".pdf",
            filetypes=[("PDF dosyası", "*.pdf")],
        )
        if path:
            self.output_path.set(path)

    def validate(self):
        if self.listbox.size() < 2:
            messagebox.showerror("Hata", "Birleştirmek için en az 2 PDF dosyası ekleyin.")
            return False
        if not self.output_path.get().strip():
            messagebox.showerror("Hata", "Lütfen çıktı dosyasının konumunu belirtin.")
            return False
        return True

    def run_task(self):
        from pypdf import PdfWriter

        paths = list(self.listbox.get(0, tk.END))
        out_path = self.output_path.get().strip()

        writer = PdfWriter()
        for i, p in enumerate(paths, start=1):
            self.log(f"Ekleniyor ({i}/{len(paths)}): {os.path.basename(p)}")
            writer.append(p)

        self.log("Kaydediliyor...")
        with open(out_path, "wb") as f:
            writer.write(f)
        self.log(f"Bitti! Kaydedildi: {out_path}")
