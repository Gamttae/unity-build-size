"""Tests for the Editor.log Build Report reader."""

from __future__ import annotations

import os
import tempfile
import unittest

from unity_build_size.editorlog import (
    load_build_reports,
    parse_build_reports,
)
from unity_build_size.sizes import parse_size

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def fixture(name: str) -> str:
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return handle.read()


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.reports = parse_build_reports(fixture("editor-2021.log"), source="Editor.log")

    def test_finds_every_build(self):
        self.assertEqual(len(self.reports), 2)
        self.assertEqual([report.index for report in self.reports], [1, 2])

    def test_categories(self):
        first = self.reports[0]
        self.assertEqual(len(first.categories), 10)
        names = [category.name for category in first.categories]
        self.assertEqual(names[0], "Textures")
        self.assertIn("Included DLLs", names)
        self.assertNotIn("Total User Assets", names)
        textures = first.categories[0]
        self.assertEqual(textures.size, parse_size("1.2 mb"))
        self.assertAlmostEqual(textures.percent or 0, 14.5)

    def test_totals(self):
        first = self.reports[0]
        self.assertEqual(first.total_user_assets, parse_size("4.8 mb"))
        self.assertEqual(first.complete_build_size, parse_size("8.3 mb"))
        self.assertEqual(first.total, parse_size("8.3 mb"))

    def test_assets(self):
        second = self.reports[1]
        self.assertEqual(len(second.assets), 13)
        self.assertEqual(second.assets[0].path, "Assets/Scenes/Main.unity")
        self.assertEqual(second.assets[0].size, parse_size("1.1 mb"))
        self.assertTrue(
            any(asset.path.endswith("font_latin_fallback.ttf") for asset in second.assets)
        )

    def test_line_numbers(self):
        self.assertLess(self.reports[0].line, self.reports[1].line)
        self.assertGreater(self.reports[0].line, 1)

    def test_2019_variant_without_percent_on_total(self):
        reports = parse_build_reports(fixture("editor-2019.log"))
        self.assertEqual(len(reports), 1)
        report = reports[0]
        self.assertEqual(len(report.categories), 10)
        self.assertEqual(len(report.assets), 10)
        self.assertEqual(report.complete_build_size, parse_size("14.1 mb"))
        self.assertEqual(report.category_size("Sounds"), parse_size("1.5 mb"))

    def test_2022_log_with_unnamed_assets_and_interleaved_lines(self):
        report = parse_build_reports(fixture("editor-2022.log"))[0]
        self.assertEqual(len(report.categories), 10)
        self.assertEqual(report.complete_build_size, parse_size("186.4 mb"))
        self.assertEqual(report.total_user_assets, parse_size("110.9 mb"))
        # Nine asset rows, including a Built-in entry, a byte-sized file and one
        # unrelated licensing line in the middle that must not end the list.
        self.assertEqual(len(report.assets), 9)
        self.assertTrue(report.assets[0].path.startswith("Built-in Texture2D:"))
        self.assertEqual(report.assets[-1].path, "Assets/Data/tiny_flag.bin")
        self.assertEqual(report.assets[-1].size, 5120)

    def test_unity_6_log(self):
        report = parse_build_reports(fixture("editor-6000.log"))[0]
        self.assertEqual(len(report.categories), 10)
        self.assertEqual(len(report.assets), 9)
        self.assertEqual(report.complete_build_size, parse_size("214.1 mb"))
        self.assertEqual(report.category_size("Textures"), parse_size("58.3 mb"))
        self.assertEqual(report.category_size("Scripts"), parse_size("3.4 mb"))
        self.assertAlmostEqual(report.categories[0].percent or 0, 34.1)
        self.assertEqual(report.assets[-1].path, "Assets/Data/version.txt")
        self.assertEqual(report.total, parse_size("214.1 mb"))

    def test_pre_2022_complete_size_label(self):
        text = (
            "Build Report\n"
            "Uncompressed usage by category:\n"
            "Textures               2.0 mb\t 80.0% \n"
            "Complete size          2.5 mb\t 100.0% \n"
            "\n"
            "Used Assets, sorted by uncompressed size:\n"
            " 2.0 mb\t 80.0% Assets/tex.png\n"
        )
        report = parse_build_reports(text)[0]
        self.assertEqual(report.complete_build_size, parse_size("2.5 mb"))
        self.assertEqual(len(report.categories), 1)
        self.assertEqual(report.categories[0].name, "Textures")

    def test_byte_unit_on_asset_rows(self):
        text = (
            "Build Report\n"
            "Uncompressed usage by category:\n"
            "Textures               2.0 mb\t 80.0% \n"
            "Complete build size    2.5 mb\n"
            "\n"
            "Used Assets, sorted by uncompressed size:\n"
            " 512 b\t 0.0% Assets/tiny.bin\n"
        )
        report = parse_build_reports(text)[0]
        self.assertEqual(report.assets[0].size, 512)

    def test_ignores_log_noise(self):
        text = "Total: 4.2 seconds (this is not a build report)\nBuild succeeded.\n"
        self.assertEqual(parse_build_reports(text), [])

    def test_requires_a_table(self):
        text = "Build Report\n\nBuild succeeded.\n"
        self.assertEqual(parse_build_reports(text), [])

    def test_tolerates_missing_percent_column(self):
        text = (
            "Build Report\n"
            "Uncompressed usage by category:\n"
            "Textures               2.0 mb\n"
            "Sounds                 0.5 mb\n"
            "Complete build size    6.0 mb\n"
            "\n"
            "Used Assets, sorted by uncompressed size:\n"
            " 2.0 mb\t Assets/tex.png\n"
        )
        report = parse_build_reports(text)[0]
        self.assertEqual(len(report.categories), 2)
        self.assertIsNone(report.categories[0].percent)
        self.assertEqual(report.assets[0].path, "Assets/tex.png")


class LoadTests(unittest.TestCase):
    def test_loads_from_disk_with_utf16(self):
        text = fixture("editor-2019.log")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Editor.log")
            with open(path, "wb") as handle:
                handle.write(text.encode("utf-16"))
            reports = load_build_reports(path)
        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0].source, path)


if __name__ == "__main__":
    unittest.main()
