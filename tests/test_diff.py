"""Tests for comparing two builds."""

from __future__ import annotations

import os
import unittest

from unity_build_size.diffing import (
    AssetDelta,
    Side,
    diff_sides,
    side_from_folder,
    side_from_report,
)
from unity_build_size.editorlog import parse_build_reports
from unity_build_size.folder import scan_dir
from unity_build_size.sizes import parse_size

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def reports(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return parse_build_reports(handle.read(), source=name)


class SideTests(unittest.TestCase):
    def setUp(self):
        self.first, self.second = reports("editor-2021.log")

    def test_side_from_report(self):
        side = side_from_report(self.first, label="old.log")
        self.assertEqual(side.label, "old.log")
        self.assertIn("build 1", side.detail)
        self.assertEqual(side.total, parse_size("8.3 mb"))
        self.assertEqual(side.categories["Textures"], parse_size("1.2 mb"))
        self.assertEqual(side.assets["Assets/Scenes/Main.unity"], parse_size("0.9 mb"))

    def test_side_from_folder(self):
        folder = scan_dir(FIXTURES)
        side = side_from_folder(folder)
        self.assertEqual(side.total, folder.total)
        self.assertEqual(len(side.assets), len(folder.files))
        self.assertEqual(side.detail, f"{len(folder.files):,} files")


class DiffTests(unittest.TestCase):
    def setUp(self):
        first, second = reports("editor-2021.log")
        self.diff = diff_sides(
            side_from_report(first, "old.log"), side_from_report(second, "new.log")
        )

    def test_total_delta(self):
        self.assertEqual(self.diff.delta, parse_size("12.1 mb") - parse_size("8.3 mb"))

    def test_categories_keep_order_and_add_new(self):
        names = [category.name for category in self.diff.categories]
        self.assertEqual(names[0], "Textures")
        textures = self.diff.categories[0]
        self.assertEqual(textures.delta, parse_size("2.6 mb") - parse_size("1.2 mb"))

    def test_assets_added_removed(self):
        added = {item.path for item in self.diff.added()}
        removed = {item.path for item in self.diff.removed()}
        self.assertIn("Assets/Art/Environment/ground_albedo_4k.png", added)
        self.assertIn("Assets/Art/Environment/ground_albedo.png", removed)

    def test_assets_sorted_by_absolute_delta(self):
        deltas = [abs(item.delta) for item in self.diff.assets]
        self.assertEqual(deltas, sorted(deltas, reverse=True))

    def test_identical_builds_have_no_asset_changes(self):
        side = side_from_report(reports("editor-2021.log")[1])
        result = diff_sides(side, side)
        self.assertEqual(result.assets, [])
        self.assertEqual(result.delta, 0)

    def test_grown_and_shrunk(self):
        old = Side("old", "", 1000, {}, {"a": 100, "b": 500})
        new = Side("new", "", 900, {}, {"a": 300, "b": 400})
        result = diff_sides(old, new)
        self.assertEqual([item.path for item in result.grown()], ["a"])
        self.assertEqual([item.path for item in result.shrunk()], ["b"])
        self.assertEqual(result.assets[0].kind, "changed")

    def test_kind_property(self):
        self.assertEqual(AssetDelta("x", None, 5).kind, "added")
        self.assertEqual(AssetDelta("x", 5, None).kind, "removed")
        self.assertEqual(AssetDelta("x", 5, 6).kind, "changed")


if __name__ == "__main__":
    unittest.main()
