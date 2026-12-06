"""Text and JSON output for build reports, folders and diffs."""

from __future__ import annotations

from collections.abc import Sequence

from .diffing import Diff, Side
from .editorlog import BuildReport
from .folder import FolderReport
from .sizes import human_delta, human_size, percent


def _pct(part: int, whole: int) -> str:
    return f"{percent(part, whole):.1f}%"


def _rows(rows: Sequence[Sequence[str]], aligns: Sequence[str]) -> list[str]:
    """Render a simple aligned table with two leading spaces."""
    if not rows:
        return []
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    lines = []
    for row in rows:
        cells = [
            cell.rjust(width) if align == "r" else cell.ljust(width)
            for cell, align, width in zip(row, aligns, widths)
        ]
        lines.append("  " + "  ".join(cells).rstrip())
    return lines


def _showing(shown: int, total: int, label: str) -> str:
    if shown <= 0 or shown >= total:
        return f"{label} ({total:,})"
    return f"{label} (top {shown:,} of {total:,})"


def render_report(
    report: BuildReport,
    version: str = "0.1.0",
    builds: int = 1,
    top: int = 15,
) -> str:
    """Readable Build Report: categories, totals, biggest assets."""
    source = report.source or "Editor.log"
    which = f"build {report.index}"
    if builds > 1:
        which += f" of {builds}"
    head = f"{source}  {which}"
    if report.line:
        head += f"  line {report.line}"
    lines = [f"unity-build-size {version}", head, ""]

    base = (
        report.complete_build_size
        or report.total_user_assets
        or sum(category.size for category in report.categories)
    )
    if report.categories:
        rows = []
        for category in report.categories:
            share = (
                f"{category.percent:.1f}%"
                if category.percent is not None
                else _pct(category.size, base)
            )
            rows.append([category.name, human_size(category.size), share])
        if report.total_user_assets is not None:
            total_share = (
                f"{report.total_user_percent:.1f}%"
                if report.total_user_percent is not None
                else _pct(report.total_user_assets, base)
            )
            rows.append(["Total User Assets", human_size(report.total_user_assets), total_share])
        if report.complete_build_size is not None:
            rows.append(["Complete build size", human_size(report.complete_build_size), ""])
        lines.append("Uncompressed usage by category")
        lines.extend(_rows(rows, ("l", "r", "r")))
        lines.append("")

    if report.assets:
        ordered = sorted(report.assets, key=lambda item: -item.size)
        shown = ordered[: top if top > 0 else len(ordered)]
        rows = []
        for asset in shown:
            share = f"{asset.percent:.1f}%" if asset.percent is not None else _pct(asset.size, base)
            rows.append([human_size(asset.size), share, asset.path])
        lines.append(_showing(len(shown), len(ordered), "Used assets"))
        lines.extend(_rows(rows, ("r", "r", "l")))
        if len(shown) < len(ordered):
            lines.append(f"  … {len(ordered) - len(shown):,} more")
        lines.append("")

    if not report.categories and not report.assets:
        lines.append("This Build Report section has no size tables.")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def render_folder(report: FolderReport, version: str = "0.1.0", top: int = 15) -> str:
    """Readable folder report: totals, types, biggest files."""
    lines = [
        f"unity-build-size {version}",
        f"{report.label}  {len(report.files):,} files, {human_size(report.total)}",
        "",
    ]
    if report.compressed_total:
        lines.append(
            f"  compressed files  {human_size(report.compressed_total)}"
            f"  ({_pct(report.compressed_total, report.total)} of the folder)"
        )
        lines.append("")

    if report.by_category:
        rows = [
            [name, human_size(size), _pct(size, report.total)]
            for name, size in report.by_category.items()
        ]
        lines.append("By type")
        lines.extend(_rows(rows, ("l", "r", "r")))
        lines.append("")

    if report.files:
        shown = report.files[: top if top > 0 else len(report.files)]
        rows = [
            [
                human_size(entry.size),
                _pct(entry.size, report.total),
                entry.rel + ("  [compressed]" if entry.compressed else ""),
            ]
            for entry in shown
        ]
        lines.append(_showing(len(shown), len(report.files), "Largest files"))
        lines.extend(_rows(rows, ("r", "r", "l")))
        if len(shown) < len(report.files):
            lines.append(f"  … {len(report.files) - len(shown):,} more")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _relative(old: int, new: int) -> str:
    if old <= 0:
        return "new" if new > 0 else "0.0%"
    return f"{percent(new - old, old):+.1f}%"


def render_diff(diff: Diff, version: str = "0.1.0", top: int = 10) -> str:
    """Category and asset level changes between two builds."""
    old, new = diff.old, diff.new
    lines = [
        f"unity-build-size {version}",
        f"diff  {old.label} ({old.detail}) -> {new.label} ({new.detail})",
        "",
        f"  {human_size(old.total)} -> {human_size(new.total)}"
        f"   {human_delta(diff.delta)}  ({_relative(old.total, new.total)})",
        "",
    ]

    if diff.categories:
        size_width = max(
            max(len(human_size(category.old)), len(human_size(category.new)))
            for category in diff.categories
        )
        rows = []
        for category in diff.categories:
            pair = (
                f"{human_size(category.old).rjust(size_width)}"
                f" -> {human_size(category.new).rjust(size_width)}"
            )
            rows.append(
                [
                    category.name,
                    pair,
                    human_delta(category.delta),
                    _relative(category.old, category.new),
                ]
            )
        lines.append("By category")
        lines.extend(_rows(rows, ("l", "l", "r", "r")))
        lines.append("")

    grown = sorted((item for item in diff.assets if item.delta > 0), key=lambda a: -a.delta)
    shrunk = sorted((item for item in diff.assets if item.delta < 0), key=lambda a: a.delta)

    def asset_lines(items, label):
        if not items:
            return
        shown = items[: top if top > 0 else len(items)]
        details = []
        for item in shown:
            before = human_size(item.old) if item.old is not None else "new"
            after = human_size(item.new) if item.new is not None else "removed"
            details.append(f"{before} -> {after}")
        width = max(len(detail) for detail in details)
        rows = [
            [human_delta(item.delta), detail.ljust(width), item.path]
            for item, detail in zip(shown, details)
        ]
        lines.append(_showing(len(shown), len(items), label))
        lines.extend(_rows(rows, ("r", "l", "l")))
        if len(shown) < len(items):
            lines.append(f"  … {len(items) - len(shown):,} more")
        lines.append("")

    asset_lines(grown, "Growth")
    asset_lines(shrunk, "Savings")

    common = set(old.assets) & set(new.assets)
    unchanged = len(common - {item.path for item in diff.assets})
    if not diff.assets:
        lines.append("No asset changed.")
        lines.append("")
    if unchanged:
        lines.append(f"  {unchanged:,} assets unchanged")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def report_json(report: BuildReport, builds: int = 1) -> dict:
    return {
        "source": report.source,
        "build": report.index,
        "builds": builds,
        "line": report.line,
        "complete_build_size": report.complete_build_size,
        "total_user_assets": report.total_user_assets,
        "categories": [
            {"name": category.name, "bytes": category.size, "percent": category.percent}
            for category in report.categories
        ],
        "assets": [
            {"path": asset.path, "bytes": asset.size, "percent": asset.percent}
            for asset in sorted(report.assets, key=lambda item: -item.size)
        ],
    }


def folder_json(report: FolderReport) -> dict:
    return {
        "root": report.root,
        "files": len(report.files),
        "total": report.total,
        "compressed_total": report.compressed_total,
        "categories": [
            {"name": name, "bytes": size, "percent": round(percent(size, report.total), 1)}
            for name, size in report.by_category.items()
        ],
        "largest": [
            {"path": entry.rel, "bytes": entry.size, "compressed": entry.compressed}
            for entry in report.files
        ],
    }


def _side_json(side: Side) -> dict:
    return {
        "label": side.label,
        "detail": side.detail,
        "total": side.total,
        "categories": [{"name": name, "bytes": size} for name, size in side.categories.items()],
    }


def diff_json(diff: Diff) -> dict:
    return {
        "old": _side_json(diff.old),
        "new": _side_json(diff.new),
        "delta": diff.delta,
        "categories": [
            {"name": category.name, "old": category.old, "new": category.new}
            for category in diff.categories
        ],
        "assets": [
            {"path": asset.path, "old": asset.old, "new": asset.new, "kind": asset.kind}
            for asset in diff.assets
        ],
    }
