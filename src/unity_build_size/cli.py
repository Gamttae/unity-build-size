"""Command line interface for ``unity-build-size``."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence

from . import __version__
from .diffing import diff_sides, side_from_folder, side_from_report
from .editorlog import load_build_reports
from .folder import FileEntry, FolderReport, scan_dir
from .render import diff_json, folder_json, render_diff, render_folder, render_report, report_json
from .sizes import SizeError, human_delta, human_size, parse_size


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="unity-build-size",
        description=(
            "See what is inside a Unity build: read the Build Report in an Editor.log, "
            "scan a built player folder, or compare two builds."
        ),
        epilog=(
            "Examples:\n"
            "  unity-build-size Editor.log\n"
            "  unity-build-size Editor.log --top 30\n"
            "  unity-build-size --dir Builds/WebGL\n"
            "  unity-build-size --diff old/Editor.log Editor.log\n"
            "  unity-build-size --diff baseline.log Editor.log --max-delta 5MB\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "path", nargs="?", metavar="LOG", help="a Unity Editor.log (or a build folder with --dir)"
    )
    parser.add_argument(
        "-d",
        "--dir",
        action="append",
        metavar="DIR",
        help="scan a built player folder instead of a log (repeatable)",
    )
    parser.add_argument(
        "--diff",
        nargs=2,
        metavar=("OLD", "NEW"),
        help="compare two builds: each may be an Editor.log or a build folder",
    )
    parser.add_argument(
        "--build",
        default="last",
        metavar="WHICH",
        help="which Build Report in the log: 'last' (default), 'all', or a number",
    )
    parser.add_argument(
        "-n",
        "--top",
        type=int,
        default=15,
        metavar="N",
        help="how many assets to list (default: 15, 0 = all)",
    )
    parser.add_argument(
        "--max-delta",
        metavar="SIZE",
        help=(
            "with --diff, fail (exit 2) when the total growth exceeds SIZE, "
            "e.g. 5MB, 500KB or 1.5GB"
        ),
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--version", action="version", version=f"unity-build-size {__version__}")
    return parser


def _emit(text: str) -> None:
    sys.stdout.write(text)
    if text and not text.endswith("\n"):
        sys.stdout.write("\n")


def _scan_many(paths: Sequence[str]) -> FolderReport:
    if len(paths) == 1:
        return scan_dir(paths[0])
    reports = [scan_dir(path) for path in paths]
    merged = FolderReport(root=", ".join(paths))
    merged.roots = [report.label for report in reports]
    for report in reports:
        prefix = report.label + "/"
        for entry in report.files:
            merged.files.append(
                FileEntry(rel=prefix + entry.rel, size=entry.size, compressed=entry.compressed)
            )
        merged.total += report.total
        merged.compressed_total += report.compressed_total
        for name, size in report.by_category.items():
            merged.by_category[name] = merged.by_category.get(name, 0) + size
        for name, size in report.by_extension.items():
            merged.by_extension[name] = merged.by_extension.get(name, 0) + size
    merged.files.sort(key=lambda item: (-item.size, item.rel))
    return merged


def _side_from_path(path: str):
    if os.path.isdir(path):
        return side_from_folder(scan_dir(path), label=os.path.basename(os.path.normpath(path)))
    reports = load_build_reports(path)
    if not reports:
        raise SystemExit(
            f"unity-build-size: no Build Report found in {path}\n"
            "  Unity only writes it when the build is made from the Build Settings window "
            "or with -quit; pass --dir to scan the built folder instead."
        )
    return side_from_report(reports[-1], label=os.path.basename(path))


def _select_build(reports, which: str):
    if which == "all":
        return reports
    if which in ("last", "", None):
        return [reports[-1]]
    try:
        number = int(which)
    except ValueError:
        raise SystemExit(
            f"unity-build-size: --build expects 'last', 'all' or a number, got {which!r}"
        ) from None
    if not 1 <= number <= len(reports):
        raise SystemExit(
            f"unity-build-size: build {number} does not exist, the log has {len(reports)}"
        )
    return [reports[number - 1]]


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    max_delta: int | None = None
    if args.max_delta is not None:
        if not args.diff:
            parser.error("--max-delta only applies to --diff OLD NEW")
        try:
            max_delta = parse_size(args.max_delta)
        except SizeError as exc:
            parser.error(f"--max-delta: {exc}")

    if args.diff:
        old_path, new_path = args.diff
        result = diff_sides(_side_from_path(old_path), _side_from_path(new_path))
        over = max_delta is not None and result.delta > max_delta
        if args.json:
            payload = {"tool": "unity-build-size", "mode": "diff", **diff_json(result)}
            if max_delta is not None:
                payload["max_delta_bytes"] = max_delta
                payload["over_budget"] = over
            _emit(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            _emit(render_diff(result, version=__version__, top=args.top))
        if over and max_delta is not None:
            print(
                f"unity-build-size: build grew by {human_delta(result.delta)}, over the "
                f"--max-delta budget of {human_size(max_delta)}",
                file=sys.stderr,
            )
            print(
                f"  {human_size(result.old.total)} -> {human_size(result.new.total)}"
                f"  ({human_delta(result.delta)})",
                file=sys.stderr,
            )
            top = max(result.assets, key=lambda asset: asset.delta, default=None)
            if top is not None and top.delta > 0:
                print(
                    f"  largest growth: {human_delta(top.delta)}  {top.path}",
                    file=sys.stderr,
                )
            print(
                "  raise --max-delta or shrink the build to pass this gate",
                file=sys.stderr,
            )
            return 1
        return 0

    if args.dir:
        folders = _scan_many(args.dir)
        if args.json:
            _emit(
                json.dumps(
                    {"tool": "unity-build-size", "mode": "folder", **folder_json(folders)},
                    indent=2,
                    ensure_ascii=False,
                )
            )
        else:
            _emit(render_folder(folders, version=__version__, top=args.top))
        return 0

    if not args.path:
        parser.error("give an Editor.log, --dir DIR, or --diff OLD NEW")

    reports = load_build_reports(args.path)
    if not reports:
        raise SystemExit(
            f"unity-build-size: no Build Report found in {args.path}\n"
            "  Unity writes it during a player build; for an already built folder use --dir."
        )
    selected = _select_build(reports, args.build)
    if args.json:
        payload = {
            "tool": "unity-build-size",
            "mode": "log",
            "builds": len(reports),
            "reports": [report_json(report, len(reports)) for report in selected],
        }
        _emit(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    chunks = [
        render_report(report, version=__version__, builds=len(reports), top=args.top)
        for report in selected
    ]
    _emit("\n".join(chunks))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
