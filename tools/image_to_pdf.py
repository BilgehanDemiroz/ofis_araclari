#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/image_to_pdf.py — Bir veya birden çok görüntüyü tek PDF'e çevirir."""

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame


class ImageToPdfFrame(BaseToolFrame):
    title = "Resim -> PDF"
    description = "Bir veya birden fazla JPG/PNG görüntüsünü, aşağıdaki sırayla, tek bir PDF dosyasına çevirir."

    def build_ui(self):
        self.output_path = tk.StringVar()

        ttk.Label(self.body, text="Görüntüler (sıra önemli, her biri ayrı bir sayfa olur):").grid(row=0, column=0, columnspan=3, sticky="w")

        list_frame = ttk.Frame(self.body)
        list_frame.grid(row=1, column=0, columnspan=3, sticky="we", pady=(4, 4))
        self.listbox = tk.Listbox(list_frame, height=8, selectmode=tk.EXTENDED)
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")

        btns = ttk.Frame(self.body)
        btns.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Button(btns, text="Görüntü Ekle...", command=self._add_files).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="Seçileni Kaldır", command=self._remove_selected).pack(side="left", padx=6)
        ttk.Button(btns, text="Yukarı Taşı", command=lambda: self._move(-1)).pack(side="left", padx=6)
        ttk.Button(btns, text="Aşağı Taşı", command=lambda: self._move(1)).pack(side="left", padx=6)

        ttk.Label(self.body, text="Çıktı PDF dosyası:").grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Entry(self.body, textvariable=self.output_path, width=60).grid(row=4, column=0, columnspan=2, sticky="we")
        ttk.Button(self.body, text="Kaydet konumu...", command=self._choose_output).grid(row=4, column=2, padx=6)
        self.body.columnconfigure(0, weight=1)
        self.body.columnconfigure(1, weight=1)

    def _add_files(self):
        paths = filedialog.askopenfilenames(
            title="Görüntü dosyaları seç",
            filetypes=[("Görüntü dosyaları", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff"), ("Tüm dosyalar", "*.*")],
        )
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
            title="PDF'i nereye kaydedeyim?", defaultextension=".pdf", filetypes=[("PDF dosyası", "*.pdf")]
        )
        if path:
            self.output_path.set(path)

    def validate(self):
        if self.listbox.size() < 1:
            messagebox.showerror("Hata", "En az bir görüntü ekleyin.")
            return False
        if not self.output_path.get().strip():
            messagebox.showerror("Hata", "Lütfen çıktı dosyasının konumunu belirtin.")
            return False
        return True

    def run_task(self):
        from PIL import Image

        paths = list(self.listbox.get(0, tk.END))
        out_path = self.output_path.get().strip()

        images = []
        for i, p in enumerate(paths, start=1):
            self.log(f"Açılıyor ({i}/{len(paths)}): {os.path.basename(p)}")
            img = Image.open(p)
            # PDF, RGBA/paletli görüntüleri desteklemez -> RGB'ye çevir
            images.append(img.convert("RGB"))

        self.log("PDF oluşturuluyor...")
        first, rest = images[0], images[1:]
        first.save(out_path, save_all=True, append_images=rest)
        self.log(f"Bitti! Kaydedildi: {out_path}")
