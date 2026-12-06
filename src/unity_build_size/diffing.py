"""Compare two builds: category by category and asset by asset."""

from __future__ import annotations

from dataclasses import dataclass, field

from .editorlog import BuildReport
from .folder import FolderReport


@dataclass
class Side:
    """One build, reduced to what a comparison needs."""

    label: str
    detail: str
    total: int
    categories: dict[str, int] = field(default_factory=dict)
    assets: dict[str, int] = field(default_factory=dict)


@dataclass
class CategoryDelta:
    name: str
    old: int
    new: int

    @property
    def delta(self) -> int:
        return self.new - self.old


@dataclass
class AssetDelta:
    path: str
    old: int | None
    new: int | None

    @property
    def delta(self) -> int:
        return (self.new or 0) - (self.old or 0)

    @property
    def kind(self) -> str:
        if self.old is None:
            return "added"
        if self.new is None:
            return "removed"
        return "changed"


@dataclass
class Diff:
    old: Side
    new: Side
    categories: list[CategoryDelta] = field(default_factory=list)
    assets: list[AssetDelta] = field(default_factory=list)

    @property
    def delta(self) -> int:
        return self.new.total - self.old.total

    def added(self) -> list[AssetDelta]:
        return [item for item in self.assets if item.kind == "added"]

    def removed(self) -> list[AssetDelta]:
        return [item for item in self.assets if item.kind == "removed"]

    def grown(self) -> list[AssetDelta]:
        return [item for item in self.assets if item.kind == "changed" and item.delta > 0]

    def shrunk(self) -> list[AssetDelta]:
        return [item for item in self.assets if item.kind == "changed" and item.delta < 0]


def side_from_report(report: BuildReport, label: str = "") -> Side:
    """Turn a parsed Build Report into a comparison side."""
    categories = {category.name: category.size for category in report.categories}
    assets = {asset.path: asset.size for asset in report.assets}
    detail = f"build {report.index}" if report.index else "build"
    if report.complete_build_size:
        detail += ", complete build size"
    elif report.total_user_assets:
        detail += ", user assets"
    return Side(
        label=label or report.source or "build",
        detail=detail,
        total=report.total,
        categories=categories,
        assets=assets,
    )


def side_from_folder(report: FolderReport, label: str = "") -> Side:
    """Turn a scanned folder into a comparison side."""
    assets = {entry.rel: entry.size for entry in report.files}
    detail = f"{len(report.files):,} files"
    return Side(
        label=label or report.label,
        detail=detail,
        total=report.total,
        categories=dict(report.by_category),
        assets=assets,
    )


def diff_sides(old: Side, new: Side) -> Diff:
    """Build the category and asset diff between two sides."""
    names = list(old.categories)
    names.extend(name for name in new.categories if name not in old.categories)
    categories = [
        CategoryDelta(name=name, old=old.categories.get(name, 0), new=new.categories.get(name, 0))
        for name in names
    ]

    paths = set(old.assets) | set(new.assets)
    assets = [
        AssetDelta(path=path, old=old.assets.get(path), new=new.assets.get(path))
        for path in paths
        if old.assets.get(path) != new.assets.get(path)
    ]
    assets.sort(key=lambda item: (-abs(item.delta), item.path))
    return Diff(old=old, new=new, categories=categories, assets=assets)
