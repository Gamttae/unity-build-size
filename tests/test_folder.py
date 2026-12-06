"""Tests for scanning a built player folder."""

from __future__ import annotations

import os
import tempfile
import unittest

from unity_build_size.folder import category_for, scan_dir


class CategoryTests(unittest.TestCase):
    def test_known_extensions(self):
        self.assertEqual(category_for("png"), "Textures")
        self.assertEqual(category_for("fbx"), "Meshes")
        self.assertEqual(category_for("wav"), "Sounds")
        self.assertEqual(category_for("cs"), "Scripts")
        self.assertEqual(category_for("wasm"), "Web runtime")

    def test_unknown_extension(self):
        self.assertEqual(category_for("blend"), "Other")
        self.assertEqual(category_for(""), "Other")


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self._write("Build/WebGL.wasm", 2000)
        self._write("Build/WebGL.data", 3000)
        self._write("Build/WebGL.data.gz", 1000)
        self._write("TemplateData/style.css", 500)
        self._write("index.html", 400)
        self._write("StreamingAssets/intro.mp4", 5000)
        self._write("StreamingAssets/level1.asset", 700)
        self._write(".DS_Store", 10)
        self._write("Thumbs.db", 10)

    def _write(self, rel, size):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"\0" * size)

    def test_totals_and_files(self):
        report = scan_dir(self.root)
        self.assertEqual(report.total, 2000 + 3000 + 1000 + 500 + 400 + 5000 + 700)
        self.assertEqual(len(report.files), 7)
        self.assertEqual(report.compressed_total, 1000)

    def test_categories(self):
        report = scan_dir(self.root)
        self.assertEqual(report.by_category["Video"], 5000)
        self.assertEqual(report.by_category["Web runtime"], 2000 + 400 + 500)
        self.assertEqual(report.by_category["Data"], 3000 + 1000)
        self.assertEqual(report.by_category["Other Assets"], 700)
        self.assertNotIn("Other", report.by_category)

    def test_sorted_largest_first(self):
        report = scan_dir(self.root)
        sizes = [entry.size for entry in report.files]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        self.assertEqual(report.files[0].rel, "StreamingAssets/intro.mp4")

    def test_compressed_flag_and_extension(self):
        report = scan_dir(self.root)
        packed = [entry for entry in report.files if entry.compressed]
        self.assertEqual([entry.rel for entry in packed], ["Build/WebGL.data.gz"])
        self.assertEqual(packed[0].extension, "data")

    def test_missing_folder(self):
        with self.assertRaises(NotADirectoryError):
            scan_dir(os.path.join(self.root, "nope"))


if __name__ == "__main__":
    unittest.main()
