"""Byte sizes as Unity prints them, and as people read them."""

from __future__ import annotations

import re

UNITS = {
    "b": 1,
    "byte": 1,
    "bytes": 1,
    "kb": 1 << 10,
    "mb": 1 << 20,
    "gb": 1 << 30,
    "tb": 1 << 40,
}

_SIZE = re.compile(r"^\s*(?P<value>\d+(?:[.,]\d+)?)\s*(?P<unit>[a-zA-Z]+)?\s*$")


class SizeError(ValueError):
    """A size string could not be parsed."""


def parse_size(text: str) -> int:
    """Parse ``1.6 mb``, ``512.0 KB``, ``896 bytes`` into a byte count.

    Unity reports in binary units, so ``1 kb`` is 1024 bytes here.
    """
    match = _SIZE.match(text)
    if not match:
        raise SizeError(f"not a size: {text!r}")
    value = float(match.group("value").replace(",", "."))
    unit = (match.group("unit") or "bytes").lower()
    if unit not in UNITS:
        raise SizeError(f"unknown size unit: {text!r}")
    return round(value * UNITS[unit])


def parse_percent(text: str) -> float | None:
    """Parse ``12.8%`` (or a bare number) into a float percentage."""
    if not text:
        return None
    cleaned = text.strip().rstrip("%")
    try:
        return float(cleaned)
    except ValueError:
        return None


def human_size(size: int) -> str:
    """Format a byte count the way a build report reads: ``68.5 MB``."""
    sign = "-" if size < 0 else ""
    value = abs(int(size))
    for unit, factor in (("TB", 1 << 40), ("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if value >= factor:
            return f"{sign}{value / factor:.1f} {unit}"
    return f"{sign}{value} B"


def human_delta(size: int) -> str:
    """Signed, three-character-column friendly version: ``+720.0 KB``."""
    if size == 0:
        return "0 B"
    text = human_size(abs(size))
    return f"{'+' if size > 0 else '-'}{text}"


def percent(part: int, whole: int) -> float:
    """Percentage without dividing by zero."""
    if whole <= 0:
        return 0.0
    return 100.0 * part / whole
