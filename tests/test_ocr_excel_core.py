#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/test_ocr_excel_core.py
============================
ocr_excel_core modülünün kritik fonksiyonları için birim testleri.

Çalıştırmak için:
    python3 -m pytest tests/ -v
veya:
    python3 tests/test_ocr_excel_core.py
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tools.ocr_excel_core import (
    _clean_token,
    _parse_cell_value,
    _merge_lira_prefix_tokens,
)


class TestCleanToken(unittest.TestCase):
    def test_t_prefix_as_lira(self):
        self.assertEqual(_clean_token("t500"), "₺500")

    def test_uppercase_T_prefix(self):
        self.assertEqual(_clean_token("T500"), "₺500")

    def test_O_to_0(self):
        self.assertEqual(_clean_token("1OO"), "100")

    def test_S_to_5(self):
        self.assertEqual(_clean_token("S0"), "50")

    def test_s_to_5(self):
        self.assertEqual(_clean_token("s0"), "50")

    def test_percent_X(self):
        result = _clean_token("28X")
        self.assertIn("%", result)

    def test_percent_96(self):
        self.assertEqual(_clean_token("10096"), "100%")

    def test_real_round_80000_not_corrupted(self):
        """80000 (seksen bin) ₺ misread değil — değiştirilmemeli."""
        self.assertEqual(_clean_token("80000"), "80000")

    def test_real_round_850000_not_corrupted(self):
        """850000 gerçek bir sayı olabilir — sessizce bozulmamalı."""
        self.assertEqual(_clean_token("850000"), "850000")

    def test_short_8_not_replaced(self):
        """800 → 800 (kısa sayı, değiştirilmemeli)."""
        self.assertEqual(_clean_token("800"), "800")

    def test_empty(self):
        self.assertEqual(_clean_token(""), "")

    def test_plain_word(self):
        self.assertEqual(_clean_token("Gül"), "Gül")

    def test_plain_number(self):
        self.assertEqual(_clean_token("100"), "100")


class TestParseCellValue(unittest.TestCase):
    def test_lira_with_comma(self):
        val, fmt = _parse_cell_value("450,00 ₺")
        self.assertAlmostEqual(val, 450.0)
        self.assertIn("₺", fmt)

    def test_lira_thousands(self):
        val, fmt = _parse_cell_value("1.600,00 ₺")
        self.assertAlmostEqual(val, 1600.0)
        self.assertIn("₺", fmt)

    def test_lira_no_separator_heuristic(self):
        """15000 ₺ → virgül yok, ₺ var, 100'ün katı → 150.0."""
        val, fmt = _parse_cell_value("15000 ₺")
        self.assertAlmostEqual(val, 150.0)
        self.assertIn("₺", fmt)

    def test_t_prefix_lira(self):
        val, fmt = _parse_cell_value("t500,00")
        self.assertAlmostEqual(val, 500.0)
        self.assertIn("₺", fmt)

    def test_t_suffix_lira(self):
        val, fmt = _parse_cell_value("525,00 t")
        self.assertAlmostEqual(val, 525.0)
        self.assertIn("₺", fmt)

    def test_percent(self):
        val, fmt = _parse_cell_value("28,00%")
        self.assertAlmostEqual(val, 0.28)
        self.assertIn("%", fmt)

    def test_plain_integer(self):
        val, fmt = _parse_cell_value("100")
        self.assertEqual(val, 100)
        self.assertIsInstance(val, int)

    def test_date_protected(self):
        val, fmt = _parse_cell_value("15.03.2009")
        self.assertIsInstance(val, str)
        self.assertIsNone(fmt)

    def test_text_untouched(self):
        val, fmt = _parse_cell_value("Cep Telefonu")
        self.assertEqual(val, "Cep Telefonu")
        self.assertIsNone(fmt)

    def test_empty(self):
        val, fmt = _parse_cell_value("")
        self.assertEqual(val, "")
        self.assertIsNone(fmt)

    def test_non_string_passthrough(self):
        val, fmt = _parse_cell_value(42)
        self.assertEqual(val, 42)
        self.assertIsNone(fmt)

    def test_force_currency(self):
        val, fmt = _parse_cell_value("575", force_currency=True)
        self.assertIsNotNone(fmt)
        self.assertIn("₺", fmt)


class TestMergeLiraPrefixTokens(unittest.TestCase):
    def _w(self, text, x=0, x2=20):
        return {"text": text, "x": x, "x2": x2, "mid_x": (x+x2)/2, "top": 0, "height": 15, "conf": 90}

    def test_ge_merged(self):
        words = [self._w("ge", 0, 15), self._w("500,00", 18, 60)]
        result = _merge_lira_prefix_tokens(words)
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0]["text"].startswith("₺"))

    def test_g_merged(self):
        words = [self._w("g", 0, 10), self._w("250,00", 13, 50)]
        result = _merge_lira_prefix_tokens(words)
        self.assertEqual(len(result), 1)

    def test_non_ghost_not_merged(self):
        words = [self._w("Gül", 0, 20), self._w("100", 25, 50)]
        result = _merge_lira_prefix_tokens(words)
        self.assertEqual(len(result), 2)

    def test_single_word(self):
        words = [self._w("500")]
        result = _merge_lira_prefix_tokens(words)
        self.assertEqual(len(result), 1)

    def test_ghost_at_end_not_merged(self):
        words = [self._w("100"), self._w("ge")]
        result = _merge_lira_prefix_tokens(words)
        self.assertEqual(len(result), 2)

    def test_at_sign_merged(self):
        """'@' Tesseract'ın ₺'yi @ olarak okuması — birleştirilmeli."""
        words = [self._w("@", 0, 12), self._w("55,00", 15, 60)]
        result = _merge_lira_prefix_tokens(words)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], "₺55,00")


if __name__ == "__main__":
    unittest.main(verbosity=2)
