#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
main.py
=======
Dosya Araç Kutusu — ana giriş noktası.

Sol tarafta araç listesi, sağ tarafta seçilen aracın paneli olan bir
"kabuk" (shell) penceresi. Yeni bir araç eklemek için:
  1) tools/ klasörüne, BaseToolFrame'den türeyen yeni bir sınıf yaz.
  2) Aşağıdaki TOOLS listesine (isim, sınıf) olarak ekle.

TAMAMEN YEREL / OFFLINE ÇALIŞIR: Hiçbir dosya internete gönderilmez.
"""

import sys
import tkinter as tk
from tkinter import ttk

from tools.excel_converter import ExcelConverterFrame
from tools.word_to_pdf import WordToPdfFrame
from tools.pdf_to_word import PdfToWordFrame
from tools.pdf_merge import PdfMergeFrame
from tools.pdf_split import PdfSplitFrame
from tools.pdf_compress import PdfCompressFrame
from tools.image_to_pdf import ImageToPdfFrame
from tools.pdf_to_image import PdfToImageFrame
from tools.watermark import WatermarkFrame
from tools.pdf_encrypt import PdfEncryptFrame

TOOLS = [
    ("Dosya -> Excel", ExcelConverterFrame),
    ("Word -> PDF", WordToPdfFrame),
    ("PDF -> Word", PdfToWordFrame),
    ("PDF Birleştir", PdfMergeFrame),
    ("PDF Böl", PdfSplitFrame),
    ("PDF Sıkıştır", PdfCompressFrame),
    ("Resim -> PDF", ImageToPdfFrame),
    ("PDF -> Resim", PdfToImageFrame),
    ("Filigran Ekle", WatermarkFrame),
    ("PDF Şifrele / Kaldır", PdfEncryptFrame),
]


class MainApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Dosya Araç Kutusu (Yerel / Offline)")
        self.geometry("1000x660")
        self.minsize(780, 480)

        note = "Bu program tamamen bilgisayarınızda çalışır; hiçbir dosya internete gönderilmez."
        ttk.Label(self, text=note, foreground="#555").pack(anchor="w", padx=10, pady=(8, 0))

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=10, pady=10)

        # Sol: araç listesi
        sidebar = ttk.Frame(body, width=230)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        ttk.Label(sidebar, text="Araçlar", font=("", 11, "bold")).pack(anchor="w", pady=(0, 6))

        self.tool_listbox = tk.Listbox(sidebar, exportselection=False, activestyle="dotbox")
        for name, _cls in TOOLS:
            self.tool_listbox.insert(tk.END, name)
        self.tool_listbox.pack(fill="both", expand=True)
        self.tool_listbox.bind("<<ListboxSelect>>", self._on_tool_selected)

        # Sağ: seçilen aracın paneli
        self.content_area = ttk.Frame(body)
        self.content_area.pack(side="left", fill="both", expand=True, padx=(10, 0))

        self._current_frame = None
        self._frame_cache = {}

        self.tool_listbox.selection_set(0)
        self._show_tool(0)

    def _on_tool_selected(self, event=None):
        sel = self.tool_listbox.curselection()
        if sel:
            self._show_tool(sel[0])

    def _show_tool(self, index):
        if self._current_frame is not None:
            self._current_frame.pack_forget()

        if index not in self._frame_cache:
            _name, cls = TOOLS[index]
            self._frame_cache[index] = cls(self.content_area)

        frame = self._frame_cache[index]
        frame.pack(fill="both", expand=True)
        self._current_frame = frame


def main():
    app = MainApp()
    app.mainloop()


if __name__ == "__main__":
    main()
