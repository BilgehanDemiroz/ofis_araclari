#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/excel_converter.py
=========================
"Dosya -> Excel" aracı. PDF / taranmış görüntü / Word dosyalarını
Excel'e çevirir. Mantık ocr_excel_core.py'de; burada sadece arayüz var.
"""

import os
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from base import BaseToolFrame, pick_open_file
from tools import ocr_excel_core as core


class PreviewWindow(tk.Toplevel):
    """Excel'e kaydetmeden önce çıkan tabloyu düzenlemeye izin veren pencere."""

    def __init__(self, parent, sheets, out_path, on_done):
        super().__init__(parent)
        self.title("Önizleme ve Düzenleme")
        self.geometry("900x600")
        self.sheets = sheets
        self.out_path = out_path
        self.on_done = on_done

        self.update_idletasks()
        width, height = 900, 600
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

        ttk.Label(
            self,
            text="Dönüştürülen veriyi Excel'e kaydetmeden önce hataları düzeltebilirsiniz.\n"
                 "Düzenlemek için bir hücreye çift tıklayın.",
            justify=tk.CENTER,
        ).pack(pady=10)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.trees = {}
        for sheet_name, rows in sheets.items():
            frame = ttk.Frame(self.notebook)
            self.notebook.add(frame, text=sheet_name)

            max_cols = max([len(r) for r in rows]) if rows else 0
            max_cols = max(max_cols, 1)
            columns = [f"Col{i}" for i in range(max_cols)]

            tree = ttk.Treeview(frame, columns=columns, show="headings")
            vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

            tree.grid(column=0, row=0, sticky="nsew")
            vsb.grid(column=1, row=0, sticky="ns")
            hsb.grid(column=0, row=1, sticky="ew")
            frame.grid_columnconfigure(0, weight=1)
            frame.grid_rowconfigure(0, weight=1)

            for i, col in enumerate(columns):
                tree.heading(col, text=f"Sütun {i + 1}")
                tree.column(col, width=120)

            for row in rows:
                padded_row = row + [""] * (max_cols - len(row))
                tree.insert("", tk.END, values=padded_row)

            tree.bind("<Double-1>", self._on_double_click)
            self.trees[sheet_name] = tree

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        ttk.Button(btn_frame, text="İptal", command=self._cancel).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Kaydet ve Excel'e Aktar", command=self._save).pack(side=tk.RIGHT, padx=5)

        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.grab_set()

    def _on_double_click(self, event):
        current_tab = self.notebook.select()
        sheet_name = self.notebook.tab(current_tab, "text")
        tree = self.trees[sheet_name]
        item = tree.identify_row(event.y)
        column = tree.identify_column(event.x)
        if not item or not column:
            return
        col_idx = int(column.replace("#", "")) - 1
        self._open_editor(tree, item, col_idx)

    def _open_editor(self, tree, item, col_idx):
        column = f"#{col_idx + 1}"
        x, y, width, height = tree.bbox(item, column)
        values = list(tree.item(item, "values"))
        current_val = values[col_idx] if col_idx < len(values) else ""

        entry = tk.Entry(tree)
        entry.place(x=x, y=y, width=width, height=height)
        entry.insert(0, current_val)
        entry.focus()

        def save_edit(event=None):
            if not entry.winfo_exists():
                return
            new_val = entry.get()
            values[col_idx] = new_val
            tree.item(item, values=values)
            entry.destroy()

        def on_tab(event=None):
            save_edit()
            num_cols = len(tree["columns"])
            next_col = col_idx + 1
            if next_col < num_cols:
                self._open_editor(tree, item, next_col)
            else:
                next_item = tree.next(item)
                if next_item:
                    self._open_editor(tree, next_item, 0)
            return "break"

        entry.bind("<Return>", save_edit)
        entry.bind("<FocusOut>", save_edit)
        entry.bind("<Escape>", lambda e: entry.destroy())
        entry.bind("<Tab>", on_tab)

    def _save(self):
        for sheet_name, tree in self.trees.items():
            new_rows = [list(tree.item(item, "values")) for item in tree.get_children()]
            self.sheets[sheet_name] = new_rows

        try:
            core.write_excel(self.sheets, self.out_path)
            messagebox.showinfo("Tamamlandı", f"Excel dosyası oluşturuldu:\n{self.out_path}")
        except Exception as e:
            messagebox.showerror(
                "Hata",
                f"{e}\n\nDosya başka bir programda açık olabilir. "
                "Lütfen dosyayı kapatıp tekrar deneyin. Düzenlemeleriniz korunuyor.",
            )
            return

        self.on_done()
        self.destroy()

    def _cancel(self):
        self.on_done()
        self.destroy()


class ExcelConverterFrame(BaseToolFrame):
    title = "Dosya -> Excel"
    description = (
        "PDF, taranmış/fotoğraf (JPG, PNG...) ve Word (.docx) dosyalarını Excel'e çevirir. "
        "Tamamen yerel çalışır, hiçbir dosya internete gönderilmez."
    )

    def build_ui(self):
        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.skip_preview = tk.BooleanVar(value=False)

        ttk.Label(self.body, text="Kaynak dosya (PDF / JPG / PNG / DOCX):").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Entry(self.body, textvariable=self.input_path, width=60).grid(row=1, column=0, sticky="we")
        ttk.Button(self.body, text="Seç...", command=self._choose_input).grid(row=1, column=1, padx=6)

        ttk.Label(self.body, text="Çıktı Excel dosyası:").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Entry(self.body, textvariable=self.output_path, width=60).grid(row=3, column=0, sticky="we")
        ttk.Button(self.body, text="Kaydet konumu...", command=self._choose_output).grid(row=3, column=1, padx=6)

        self.body.columnconfigure(0, weight=1)

        ttk.Checkbutton(
            self.body, text="Sonuçları önizlemeden direkt Excel'e kaydet", variable=self.skip_preview
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def _choose_input(self):
        path = pick_open_file(
            self.input_path,
            filetypes=[
                ("Desteklenen dosyalar", "*.pdf *.jpg *.jpeg *.png *.tif *.tiff *.bmp *.docx"),
                ("Tüm dosyalar", "*.*"),
            ],
            title="Dönüştürülecek dosyayı seç",
        )
        if path and not self.output_path.get():
            self.output_path.set(str(Path(path).with_suffix(".xlsx")))

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            title="Excel dosyasını nereye kaydedeyim?",
            defaultextension=".xlsx",
            filetypes=[("Excel dosyası", "*.xlsx")],
        )
        if path:
            self.output_path.set(path)

    def validate(self):
        in_path = self.input_path.get().strip()
        out_path = self.output_path.get().strip()

        if not in_path or not os.path.isfile(in_path):
            messagebox.showerror("Hata", "Lütfen geçerli bir kaynak dosya seçin.")
            return False
        if not out_path:
            messagebox.showerror("Hata", "Lütfen çıktı Excel dosyasının konumunu belirtin.")
            return False
        ext = Path(in_path).suffix.lower()
        if ext not in core.SUPPORTED_EXT:
            messagebox.showerror(
                "Hata",
                f"Desteklenmeyen dosya türü: {ext}\nDesteklenenler: {', '.join(sorted(core.SUPPORTED_EXT))}",
            )
            return False
        return True

    def run_task(self):
        in_path = self.input_path.get().strip()
        out_path = self.output_path.get().strip()

        self.log(f"Başlıyor: {in_path}")
        sheets = core.extract_file_data(in_path, self.log)

        if self.skip_preview.get():
            self.log("Excel dosyası yazılıyor...")
            core.write_excel(sheets, out_path)
            self._done_msg = f"Excel dosyası oluşturuldu:\n{out_path}"
        else:
            # Önizleme penceresi ana thread'de açılmalı
            self._pending_preview = (sheets, out_path)

    def on_success(self):
        if hasattr(self, "_pending_preview"):
            sheets, out_path = self._pending_preview
            del self._pending_preview
            PreviewWindow(self, sheets, out_path, on_done=lambda: None)
        else:
            messagebox.showinfo("Tamamlandı", getattr(self, "_done_msg", "İşlem tamamlandı."))
