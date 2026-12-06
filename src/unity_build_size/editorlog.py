"""Read the "Build Report" sections of a Unity ``Editor.log``."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .sizes import parse_percent, parse_size

_CATEGORY = re.compile(
    r"^(?P<name>[A-Za-z][A-Za-z0-9 /&()._'-]*?)\s{2,}"
    r"(?P<size>\d+(?:[.,]\d+)?\s*(?:bytes|byte|[kmgt]b|b))"
    r"(?:\s+(?P<percent>\d+(?:[.,]\d+)?%))?\s*$",
    re.IGNORECASE,
)
_ASSET = re.compile(
    r"^\s*(?P<size>\d+(?:[.,]\d+)?\s*(?:bytes|byte|[kmgt]b|b))"
    r"(?:[ \t]+(?P<percent>\d+(?:[.,]\d+)?%))?"
    r"[ \t]+(?P<path>\S.*?)\s*$",
    re.IGNORECASE,
)
#: "Complete build size" in Unity 2022+, "Complete size" before that, plus variants.
_TOTALS = {"total user assets", "complete build size", "complete size", "total"}
#: The editor log is shared with other Unity threads, so a few unrelated lines can land
#: inside the asset list. Skip them instead of ending the list at the first one.
_MAX_FOREIGN_LINES = 3


@dataclass
class Category:
    """One row of the "usage by category" table."""

    name: str
    size: int
    percent: float | None = None


@dataclass
class Asset:
    """One entry of the "used assets" list."""

    path: str
    size: int
    percent: float | None = None


@dataclass
class BuildReport:
    """A single Build Report: category table, asset list and totals."""

    source: str = ""
    index: int = 1
    line: int = 0
    categories: list[Category] = field(default_factory=list)
    assets: list[Asset] = field(default_factory=list)
    total_user_assets: int | None = None
    total_user_percent: float | None = None
    complete_build_size: int | None = None

    @property
    def total(self) -> int:
        """The most useful single number: full build, else user assets, else parts."""
        if self.complete_build_size:
            return self.complete_build_size
        if self.total_user_assets:
            return self.total_user_assets
        return sum(category.size for category in self.categories)

    def category_size(self, name: str) -> int:
        for category in self.categories:
            if category.name.lower() == name.lower():
                return category.size
        return 0


def _try_category(line: str):
    match = _CATEGORY.match(line)
    if not match:
        return None
    name = match.group("name").strip()
    if name.lower() in _TOTALS:
        return None
    try:
        size = parse_size(match.group("size"))
    except ValueError:
        return None
    return Category(name=name, size=size, percent=parse_percent(match.group("percent") or ""))


def _try_total(line: str):
    match = _CATEGORY.match(line)
    if not match:
        return None
    name = match.group("name").strip().lower()
    if name not in _TOTALS:
        return None
    try:
        size = parse_size(match.group("size"))
    except ValueError:
        return None
    return name, size, parse_percent(match.group("percent") or "")


def _try_asset(line: str):
    match = _ASSET.match(line)
    if not match:
        return None
    path = match.group("path").strip()
    if not path or path.startswith(("Total", "Uncompressed", "Used Assets")):
        return None
    try:
        size = parse_size(match.group("size"))
    except ValueError:
        return None
    return Asset(path=path, size=size, percent=parse_percent(match.group("percent") or ""))


def _parse_section(lines: list[str], start: int, stop: int, source: str, index: int):
    report = BuildReport(source=source, index=index, line=start + 1)
    text = lines[start:stop]

    table_at = None
    for offset, line in enumerate(text):
        if "Uncompressed usage by category" in line:
            table_at = offset
            break
    if table_at is not None:
        for line in text[table_at + 1 :]:
            if not line.strip():
                break
            total = _try_total(line)
            if total is not None:
                name, size, share = total
                if name.startswith("total user"):
                    report.total_user_assets = size
                    report.total_user_percent = share
                else:
                    report.complete_build_size = size
                continue
            category = _try_category(line)
            if category is None:
                break
            report.categories.append(category)

    assets_at = None
    for offset, line in enumerate(text):
        if "Used Assets" in line:
            assets_at = offset
            break
    if assets_at is not None:
        foreign = 0
        for line in text[assets_at + 1 :]:
            if line.strip() == "Build Report" or line.strip().startswith("-----"):
                break
            asset = _try_asset(line)
            if asset is None:
                if not line.strip():
                    break
                foreign += 1
                if foreign > _MAX_FOREIGN_LINES:
                    break
                continue
            foreign = 0
            report.assets.append(asset)

    return report


def parse_build_reports(text: str, source: str = "") -> list[BuildReport]:
    """Find every Build Report in an Editor.log, oldest first."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == "Build Report"]
    reports = []
    for position, start in enumerate(starts):
        stop = starts[position + 1] if position + 1 < len(starts) else len(lines)
        report = _parse_section(lines, start, stop, source, position + 1)
        if report.categories or report.assets:
            reports.append(report)
    return reports


def load_build_reports(path: str) -> list[BuildReport]:
    """Read a log file and return its Build Reports."""
    with open(path, "rb") as handle:
        data = handle.read()
    for encoding in ("utf-8-sig", "utf-16", "cp949"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = data.decode("utf-8", errors="replace")
    return parse_build_reports(text, source=path)
