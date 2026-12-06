"""Tests for size parsing and formatting."""

from __future__ import annotations

import unittest

from unity_build_size.sizes import (
    SizeError,
    human_delta,
    human_size,
    parse_percent,
    parse_size,
    percent,
)


class ParseSizeTests(unittest.TestCase):
    def test_units(self):
        self.assertEqual(parse_size("896 bytes"), 896)
        self.assertEqual(parse_size("1 kb"), 1024)
        self.assertEqual(parse_size("512.0 kb"), 512 * 1024)
        self.assertEqual(parse_size("1.6 mb"), round(1.6 * 1024 * 1024))
        self.assertEqual(parse_size("2 gb"), 2 * (1 << 30))
        self.assertEqual(parse_size("1.5 GB"), 1610612736)

    def test_decimal_comma(self):
        self.assertEqual(parse_size("2,5 mb"), parse_size("2.5 mb"))

    def test_rejects_garbage(self):
        with self.assertRaises(SizeError):
            parse_size("big")
        with self.assertRaises(SizeError):
            parse_size("12 zz")

    def test_percent(self):
        self.assertEqual(parse_percent("12.8%"), 12.8)
        self.assertEqual(parse_percent("100%"), 100.0)
        self.assertIsNone(parse_percent(""))
        self.assertIsNone(parse_percent("abc"))


class HumanSizeTests(unittest.TestCase):
    def test_units(self):
        self.assertEqual(human_size(512), "512 B")
        self.assertEqual(human_size(1024), "1.0 KB")
        self.assertEqual(human_size(int(2.6 * 1024 * 1024)), "2.6 MB")
        self.assertEqual(human_size(1 << 30), "1.0 GB")

    def test_negative_and_delta(self):
        self.assertEqual(human_size(-2048), "-2.0 KB")
        self.assertEqual(human_delta(1536), "+1.5 KB")
        self.assertEqual(human_delta(-1536), "-1.5 KB")
        self.assertEqual(human_delta(0), "0 B")

    def test_percent_ratio(self):
        self.assertAlmostEqual(percent(1, 4), 25.0)
        self.assertEqual(percent(1, 0), 0.0)


if __name__ == "__main__":
    unittest.main()
