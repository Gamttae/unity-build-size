"""Tests for the text and JSON renderers."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from unity_build_size.diffing import diff_sides, side_from_report
from unity_build_size.editorlog import parse_build_reports
from unity_build_size.folder import scan_dir
from unity_build_size.render import (
    diff_json,
    folder_json,
    render_diff,
    render_folder,
    render_report,
    report_json,
)
from unity_build_size.sizes import parse_size

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def reports(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return parse_build_reports(handle.read(), source=name)


class ReportRenderTests(unittest.TestCase):
    def setUp(self):
        self.reports = reports("editor-2021.log")

    def test_header_and_totals(self):
        text = render_report(self.reports[1], builds=2)
        self.assertIn("unity-build-size", text)
        self.assertIn("build 2 of 2", text)
        self.assertIn("Total User Assets", text)
        self.assertIn("Complete build size", text)
        self.assertIn("12.1 MB", text)

    def test_keeps_logged_percentages(self):
        text = render_report(self.reports[1])
        self.assertIn("21.4%", text)

    def test_top_limits_asset_rows(self):
        text = render_report(self.reports[1], top=3)
        self.assertIn("top 3 of 13", text)
        self.assertIn("… 10 more", text)
        self.assertNotIn("font_latin_fallback.ttf", text)

    def test_top_zero_lists_everything(self):
        text = render_report(self.reports[1], top=0)
        self.assertIn("font_latin_fallback.ttf", text)
        self.assertNotIn("more", text)

    def test_json(self):
        payload = report_json(self.reports[1], builds=2)
        self.assertEqual(payload["build"], 2)
        self.assertEqual(payload["builds"], 2)
        self.assertEqual(payload["complete_build_size"], parse_size("12.1 mb"))
        self.assertEqual(payload["categories"][0]["name"], "Textures")
        self.assertEqual(payload["categories"][0]["percent"], 21.4)
        self.assertEqual(
            payload["assets"][0]["path"], "Assets/Art/Environment/ground_albedo_4k.png"
        )
        json.dumps(payload)


class FolderRenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for rel, size in (("a.png", 3000), ("b.wav", 1000), ("Build/x.wasm", 6000)):
            path = os.path.join(self.tmp.name, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(b"\0" * size)
        self.report = scan_dir(self.tmp.name)

    def test_text(self):
        text = render_folder(self.report)
        self.assertIn("3 files, 9.8 KB", text)
        self.assertIn("By type", text)
        self.assertIn("Web runtime", text)
        self.assertIn("Largest files", text)

    def test_json(self):
        payload = folder_json(self.report)
        self.assertEqual(payload["files"], 3)
        self.assertEqual(payload["total"], 10000)
        self.assertEqual(payload["largest"][0]["bytes"], 6000)


class DiffRenderTests(unittest.TestCase):
    def setUp(self):
        first, second = reports("editor-2021.log")
        self.diff = diff_sides(
            side_from_report(first, "old.log"), side_from_report(second, "new.log")
        )

    def test_text(self):
        text = render_diff(self.diff, top=2)
        self.assertIn("diff  old.log", text)
        self.assertIn("By category", text)
        self.assertIn("Growth", text)
        self.assertIn("Savings", text)
        self.assertIn("+", text)
        self.assertIn("assets unchanged", text)

    def test_no_change(self):
        side = side_from_report(reports("editor-2021.log")[0])
        text = render_diff(diff_sides(side, side))
        self.assertIn("No asset changed.", text)

    def test_json(self):
        payload = diff_json(self.diff)
        self.assertEqual(payload["delta"], parse_size("3.8 mb"))
        kinds = {item["kind"] for item in payload["assets"]}
        self.assertIn("added", kinds)
        self.assertIn("removed", kinds)


if __name__ == "__main__":
    unittest.main()
