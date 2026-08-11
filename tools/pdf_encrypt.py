#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/pdf_encrypt.py — PDF'e şifre ekler veya mevcut şifreyi kaldırır."""

import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file


class PdfEncryptFrame(BaseToolFrame):
    title = "PDF Şifrele / Şifre Kaldır"
    description = "Bir PDF'e açma şifresi ekler, ya da şifreli bir PDF'in şifresini kaldırır."

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.mode = tk.StringVar(value="encrypt")
        self.password = tk.StringVar()
        self.existing_password = tk.StringVar()

        ttk.Label(self.body, text="Kaynak PDF:").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=55).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı PDF:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_path, width=55).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Kaydet konumu...", command=self._choose_output).grid(row=3, column=1, padx=6)

        mode_frame = ttk.Frame(self.body)
        mode_frame.grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Radiobutton(mode_frame, text="Şifre ekle", variable=self.mode, value="encrypt", command=self._refresh_fields).pack(side="left")
        ttk.Radiobutton(mode_frame, text="Şifreyi kaldır", variable=self.mode, value="decrypt", command=self._refresh_fields).pack(side="left", padx=(12, 0))

        self.fields_frame = ttk.Frame(self.body)
        self.fields_frame.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._refresh_fields()

        self.body.columnconfigure(0, weight=1)

    def _refresh_fields(self):
        for w in self.fields_frame.winfo_children():
            w.destroy()
        if self.mode.get() == "encrypt":
            ttk.Label(self.fields_frame, text="Yeni şifre:").grid(row=0, column=0, sticky="w")
            ttk.Entry(self.fields_frame, textvariable=self.password, show="•", width=25).grid(row=0, column=1, padx=6)
        else:
            ttk.Label(self.fields_frame, text="Mevcut şifre:").grid(row=0, column=0, sticky="w")
            ttk.Entry(self.fields_frame, textvariable=self.existing_password, show="•", width=25).grid(row=0, column=1, padx=6)

    def _choose_input(self):
        pick_open_file(self.input_path, filetypes=[("PDF dosyası", "*.pdf")], title="PDF seç")

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Çıktı PDF'i nereye kaydedeyim?", defaultextension=".pdf", filetypes=[("PDF dosyası", "*.pdf")]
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
        if self.mode.get() == "encrypt" and not self.password.get():
            messagebox.showerror("Hata", "Lütfen bir şifre girin.")
            return False
        if self.mode.get() == "decrypt" and not self.existing_password.get():
            messagebox.showerror("Hata", "Lütfen PDF'in mevcut şifresini girin.")
            return False
        return True

    def run_task(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.errors import FileNotDecryptedError

        in_path = self.input_path.get().strip()
        out_path = self.output_path.get().strip()

        if self.mode.get() == "encrypt":
            self.log("PDF okunuyor...")
            reader = PdfReader(in_path)
            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            self.log("Şifreleniyor...")
            writer.encrypt(self.password.get())
            with open(out_path, "wb") as f:
                writer.write(f)
            self.log(f"Bitti! Şifreli PDF kaydedildi: {out_path}")
        else:
            self.log("Şifreli PDF açılıyor...")
            reader = PdfReader(in_path)
            if reader.is_encrypted:
                ok = reader.decrypt(self.existing_password.get())
                if not ok:
                    raise RuntimeError("Şifre yanlış görünüyor. Lütfen kontrol edip tekrar deneyin.")
            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            with open(out_path, "wb") as f:
                writer.write(f)
            self.log(f"Bitti! Şifresiz PDF kaydedildi: {out_path}")
