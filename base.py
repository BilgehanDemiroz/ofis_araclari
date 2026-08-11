#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
base.py
=======
Tüm araçların (Excel dönüştürücü, Word<->PDF, PDF Birleştir/Böl/Sıkıştır,
Resim<->PDF, Filigran, Şifrele...) ortak kullandığı iskelet:

- BaseToolFrame: her aracın kendi Frame'ini bundan türetmesi gerekir.
  Ortak olarak sağladığı şeyler: başlık, log kutusu, "Çalıştır" butonu,
  arka planda thread ile çalıştırma, hata yakalama ve gösterme.
- Dosya/klasör seçim yardımcı fonksiyonları (pick_open_file, pick_save_file...)
- check_external_tool: LibreOffice/Ghostscript gibi harici programların
  bilgisayarda kurulu olup olmadığını kontrol eder.
"""

import shutil
import threading
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox


def log(widget, text):
    """Bir Text widget'ına log satırı ekler. Arka plan thread'inden çağrılabilir
    olması gerektiğinden, gerçek widget güncellemesi widget.after(0, ...) ile
    Tk'nin ana döngüsüne devredilir (Tk widget'ları thread-safe değildir)."""
    def _append():
        widget.configure(state="normal")
        widget.insert(tk.END, text + "\n")
        widget.see(tk.END)
        widget.configure(state="disabled")

    widget.after(0, _append)


class BaseToolFrame(ttk.Frame):
    """Her araç bu sınıftan türetilir ve sadece şunları tanımlar:
    - title / description (class attribute)
    - build_ui(self): kendi dosya seçici / seçenek widget'larını self.body'e ekler
    - validate(self): "Çalıştır"a basılınca; hata varsa messagebox gösterip False döner
    - run_task(self): asıl işi yapar (ARKA PLAN thread'inde çalışır -> Tk widget'larına
      sadece self.log(...) ile eriş, doğrudan değiştirme)
    - on_success(self): iş bitince ana thread'de çağrılır (opsiyonel override)
    """

    title = "Araç"
    description = ""

    def __init__(self, parent):
        super().__init__(parent)
        self._build_common_ui()
        self.build_ui()

    def _build_common_ui(self):
        header = ttk.Label(self, text=self.title, font=("", 13, "bold"))
        header.pack(anchor="w", padx=12, pady=(12, 0))
        if self.description:
            ttk.Label(
                self, text=self.description, foreground="#555",
                wraplength=620, justify="left"
            ).pack(anchor="w", padx=12, pady=(2, 8))

        # Alt sınıfların kendi widget'larını ekleyeceği alan
        self.body = ttk.Frame(self)
        self.body.pack(fill="x", padx=12)

        self.run_btn = ttk.Button(self, text="Çalıştır", command=self._on_run_clicked)
        self.run_btn.pack(pady=10)

        ttk.Label(self, text="Durum / Kayıtlar:").pack(anchor="w", padx=12)
        self.log_widget = tk.Text(self, height=13, state="disabled", wrap="word")
        self.log_widget.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    # ---- Alt sınıfların override edeceği kısımlar ----
    def build_ui(self):
        raise NotImplementedError

    def validate(self):
        return True

    def run_task(self):
        raise NotImplementedError

    def on_success(self):
        messagebox.showinfo("Tamamlandı", "İşlem başarıyla tamamlandı.")

    # ---- Ortak yardımcılar ----
    def log(self, text):
        log(self.log_widget, text)

    def clear_log(self):
        self.log_widget.configure(state="normal")
        self.log_widget.delete("1.0", tk.END)
        self.log_widget.configure(state="disabled")

    def _on_run_clicked(self):
        if not self.validate():
            return
        self.clear_log()
        self.run_btn.configure(state="disabled")
        threading.Thread(target=self._run_wrapper, daemon=True).start()

    def _run_wrapper(self):
        try:
            self.run_task()
            self.after(0, self._handle_success)
        except Exception as e:
            tb = traceback.format_exc()
            self.log("HATA: " + str(e))
            self.log(tb)
            self.after(0, lambda err=e: messagebox.showerror("Hata", str(err)))
            self.after(0, lambda: self.run_btn.configure(state="normal"))

    def _handle_success(self):
        self.run_btn.configure(state="normal")
        self.on_success()


# ----------------------------------------------------------------------
# Dosya / klasör seçim yardımcıları
# ----------------------------------------------------------------------

def pick_open_file(var, filetypes, title="Dosya seç"):
    path = filedialog.askopenfilename(title=title, filetypes=filetypes)
    if path:
        var.set(path)
    return path


def pick_open_files(filetypes, title="Dosyaları seç"):
    return list(filedialog.askopenfilenames(title=title, filetypes=filetypes))


def pick_save_file(var, defaultext, filetypes, title="Kaydet"):
    path = filedialog.asksaveasfilename(
        title=title, defaultextension=defaultext, filetypes=filetypes
    )
    if path:
        var.set(path)
    return path


def pick_directory(var, title="Klasör seç"):
    path = filedialog.askdirectory(title=title)
    if path:
        var.set(path)
    return path


def check_external_tool(cmd_names):
    """Verilen komut adlarından (örn. ["soffice", "soffice.exe"]) sistemde
    kurulu olan ilkinin tam yolunu döndürür, hiçbiri yoksa None."""
    for name in cmd_names:
        found = shutil.which(name)
        if found:
            return found
    return None


def make_file_row(parent, row, label_text, var, browse_cmd, entry_width=55):
    """Tek satırlık 'Etiket + Entry + Seç... butonu' bileşeni oluşturan
    tekrar eden kalıp için kısayol."""
    ttk.Label(parent, text=label_text).grid(row=row, column=0, columnspan=2, sticky="w", pady=(8, 0))
    ttk.Entry(parent, textvariable=var, width=entry_width).grid(row=row + 1, column=0, sticky="we")
    ttk.Button(parent, text="Seç...", command=browse_cmd).grid(row=row + 1, column=1, padx=6)
    parent.columnconfigure(0, weight=1)
