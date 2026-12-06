"""Inspect a built player folder file by file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# Extensions grouped the way Unity's Build Report groups them.
EXTENSION_CATEGORIES = {
    # Textures
    "png": "Textures",
    "jpg": "Textures",
    "jpeg": "Textures",
    "tga": "Textures",
    "psd": "Textures",
    "tif": "Textures",
    "tiff": "Textures",
    "exr": "Textures",
    "hdr": "Textures",
    "dds": "Textures",
    "ktx": "Textures",
    "ktx2": "Textures",
    "basis": "Textures",
    "crn": "Textures",
    "bmp": "Textures",
    "gif": "Textures",
    # Meshes
    "fbx": "Meshes",
    "obj": "Meshes",
    "dae": "Meshes",
    "3ds": "Meshes",
    # Animations
    "anim": "Animations",
    "controller": "Animations",
    "mask": "Animations",
    "playable": "Animations",
    # Sounds
    "wav": "Sounds",
    "mp3": "Sounds",
    "ogg": "Sounds",
    "oga": "Sounds",
    "aif": "Sounds",
    "aiff": "Sounds",
    "flac": "Sounds",
    "m4a": "Sounds",
    # Video
    "mp4": "Video",
    "webm": "Video",
    "mov": "Video",
    "ogv": "Video",
    # Shaders
    "shader": "Shaders",
    "cginc": "Shaders",
    "hlsl": "Shaders",
    "glsl": "Shaders",
    "compute": "Shaders",
    # Scripts and managed code
    "cs": "Scripts",
    "js": "Scripts",
    "jslib": "Scripts",
    "dll": "Included DLLs",
    "so": "Included DLLs",
    "dylib": "Included DLLs",
    # Fonts
    "ttf": "Fonts",
    "otf": "Fonts",
    "woff": "Fonts",
    "woff2": "Fonts",
    # Scenes, materials, prefabs
    "unity": "Scenes",
    "mat": "Materials",
    "prefab": "Prefabs",
    "asset": "Other Assets",
    "bundle": "Asset bundles",
    "unity3d": "Asset bundles",
    # Web player
    "wasm": "Web runtime",
    "js.mem": "Web runtime",
    "html": "Web runtime",
    "css": "Web runtime",
    "ico": "Web runtime",
    # Data
    "data": "Data",
    "json": "Data",
    "xml": "Data",
    "csv": "Data",
    "txt": "Data",
    "md": "Data",
    "resS": "Data",
    "resource": "Data",
    "bytes": "Data",
}

_COMPRESSED_SUFFIXES = (".gz", ".br", ".unityweb", ".lz4", ".lzma")
_SKIP_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}


@dataclass
class FileEntry:
    rel: str
    size: int
    compressed: bool = False

    @property
    def extension(self) -> str:
        name = self.rel
        for suffix in _COMPRESSED_SUFFIXES:
            if name.lower().endswith(suffix):
                name = name[: -len(suffix)]
                break
        base = os.path.basename(name)
        if "." not in base:
            return ""
        return base.rsplit(".", 1)[1].lower()


def category_for(extension: str) -> str:
    """Map a file extension onto a Build Report style category."""
    return EXTENSION_CATEGORIES.get(extension, "Other")


@dataclass
class FolderReport:
    """Sizes of a built player folder, grouped by type."""

    root: str
    files: list[FileEntry] = field(default_factory=list)
    by_category: dict[str, int] = field(default_factory=dict)
    by_extension: dict[str, int] = field(default_factory=dict)
    total: int = 0
    compressed_total: int = 0
    roots: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        if len(self.roots) > 1:
            return ", ".join(self.roots)
        return self.roots[0] if self.roots else self.root

    def category_size(self, name: str) -> int:
        return self.by_category.get(name, 0)


def _label(root: str) -> str:
    text = os.path.normpath(root)
    return os.path.basename(os.path.abspath(text)) or text


def scan_dir(path: str) -> FolderReport:
    """Walk a build folder and total every file by size and type."""
    if not os.path.isdir(path):
        raise NotADirectoryError(path)
    report = FolderReport(root=path)
    report.roots = [os.path.basename(os.path.normpath(os.path.abspath(path))) or path]
    for directory, dirnames, filenames in os.walk(path):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower() in _SKIP_NAMES:
                continue
            full = os.path.join(directory, name)
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            rel = os.path.relpath(full, path).replace(os.sep, "/")
            entry = FileEntry(
                rel=rel, size=size, compressed=name.lower().endswith(_COMPRESSED_SUFFIXES)
            )
            report.files.append(entry)
            category = category_for(entry.extension)
            report.by_category[category] = report.by_category.get(category, 0) + size
            extension = entry.extension or "(none)"
            report.by_extension[extension] = report.by_extension.get(extension, 0) + size
            report.total += size
            if entry.compressed:
                report.compressed_total += size
    report.files.sort(key=lambda item: (-item.size, item.rel))
    report.by_category = dict(
        sorted(report.by_category.items(), key=lambda item: (-item[1], item[0]))
    )
    report.by_extension = dict(
        sorted(report.by_extension.items(), key=lambda item: (-item[1], item[0]))
    )
    return report
