"""End-to-end tests for the command line interface."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from unity_build_size.cli import main

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class LogTests(unittest.TestCase):
    def setUp(self):
        self.log = os.path.join(FIXTURES, "editor-2021.log")

    def test_latest_build_by_default(self):
        code, out, _ = run([self.log])
        self.assertEqual(code, 0)
        self.assertIn("build 2 of 2", out)
        self.assertIn("12.1 MB", out)

    def test_build_one(self):
        _, out, _ = run([self.log, "--build", "1"])
        self.assertIn("build 1 of 2", out)
        self.assertIn("8.3 MB", out)

    def test_build_all(self):
        _, out, _ = run([self.log, "--build", "all"])
        self.assertIn("build 1 of 2", out)
        self.assertIn("build 2 of 2", out)

    def test_invalid_build(self):
        with self.assertRaises(SystemExit) as caught:
            run([self.log, "--build", "9"])
        self.assertIn("does not exist", str(caught.exception.code))

    def test_bad_build_argument(self):
        with self.assertRaises(SystemExit) as caught:
            run([self.log, "--build", "middle"])
        self.assertIn("--build expects", str(caught.exception.code))

    def test_top(self):
        _, out, _ = run([self.log, "--top", "2"])
        self.assertIn("top 2 of 13", out)

    def test_json(self):
        code, out, _ = run([self.log, "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["mode"], "log")
        self.assertEqual(payload["builds"], 2)
        self.assertEqual(payload["reports"][0]["build"], 2)

    def test_no_build_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Editor.log")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("just a log\n")
            with self.assertRaises(SystemExit) as caught:
                run([path])
        self.assertIn("no Build Report", str(caught.exception.code))


class FolderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = os.path.join(self.tmp.name, "a.png")
        with open(path, "wb") as handle:
            handle.write(b"\0" * 2048)
        nested = os.path.join(self.tmp.name, "Build")
        os.makedirs(nested)
        with open(os.path.join(nested, "x.wasm"), "wb") as handle:
            handle.write(b"\0" * 1024)

    def test_dir_mode(self):
        code, out, _ = run(["--dir", self.tmp.name])
        self.assertEqual(code, 0)
        self.assertIn("2 files", out)
        self.assertIn("Textures", out)

    def test_dir_json(self):
        _, out, _ = run(["--dir", self.tmp.name, "--json"])
        payload = json.loads(out)
        self.assertEqual(payload["mode"], "folder")
        self.assertEqual(payload["files"], 2)


class DiffTests(unittest.TestCase):
    def test_diff_two_logs(self):
        old = os.path.join(FIXTURES, "editor-2019.log")
        new = os.path.join(FIXTURES, "editor-2021.log")
        code, out, _ = run(["--diff", old, new])
        self.assertEqual(code, 0)
        self.assertIn("diff  editor-2019.log", out)
        self.assertIn("By category", out)

    def test_diff_json(self):
        old = os.path.join(FIXTURES, "editor-2019.log")
        new = os.path.join(FIXTURES, "editor-2021.log")
        _, out, _ = run(["--diff", old, new, "--json"])
        payload = json.loads(out)
        self.assertEqual(payload["mode"], "diff")
        self.assertIn("delta", payload)

    def test_diff_log_and_folder(self):
        folder = os.path.join(os.path.dirname(__file__))
        log = os.path.join(FIXTURES, "editor-2021.log")
        code, out, _ = run(["--diff", log, folder, "--top", "2"])
        self.assertEqual(code, 0)
        self.assertIn("Growth", out)

    def test_diff_missing_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Editor.log")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("nothing\n")
            with self.assertRaises(SystemExit) as caught:
                run(["--diff", path, path])
        self.assertIn("no Build Report", str(caught.exception.code))

    def test_max_delta_passes_when_the_build_fits_the_budget(self):
        old = os.path.join(FIXTURES, "editor-2021.log")
        new = os.path.join(FIXTURES, "editor-2019.log")
        code, _, err = run(["--diff", old, new, "--max-delta", "5MB"])
        self.assertEqual(code, 0)
        self.assertNotIn("over the", err)

    def test_max_delta_fails_with_a_reason_on_stderr(self):
        old = os.path.join(FIXTURES, "editor-2021.log")
        new = os.path.join(FIXTURES, "editor-2019.log")
        code, out, err = run(["--diff", old, new, "--max-delta", "1MB"])
        self.assertEqual(code, 1)
        self.assertIn("over the --max-delta budget of 1.0 MB", err)
        self.assertIn("largest growth", err)
        self.assertIn("12.1 MB -> 14.1 MB", err)
        # The table still prints; the gate is reported on stderr.
        self.assertIn("By category", out)

    def test_max_delta_json_reports_the_verdict(self):
        old = os.path.join(FIXTURES, "editor-2021.log")
        new = os.path.join(FIXTURES, "editor-2022.log")
        code, out, _ = run(["--diff", old, new, "--max-delta", "1KB", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertTrue(payload["over_budget"])
        self.assertEqual(payload["max_delta_bytes"], 1024)
        self.assertGreater(payload["delta"], 1024)

    def test_max_delta_needs_diff(self):
        log = os.path.join(FIXTURES, "editor-2021.log")
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main([log, "--max-delta", "5MB"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("only applies to --diff", err.getvalue())

    def test_max_delta_rejects_a_bad_size(self):
        old = os.path.join(FIXTURES, "editor-2021.log")
        new = os.path.join(FIXTURES, "editor-2019.log")
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main(["--diff", old, new, "--max-delta", "5 elephants"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--max-delta", err.getvalue())


class UsageTests(unittest.TestCase):
    def test_requires_input(self):
        with self.assertRaises(SystemExit) as caught:
            run([])
        self.assertEqual(caught.exception.code, 2)

    def test_version(self):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            main(["--version"])
        self.assertIn("unity-build-size", out.getvalue())


if __name__ == "__main__":
    unittest.main()
