"""Rectangle bands, column spans and line-to-band binding."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ._model import Line, Rect

_MIN_RECT_PT = 1.5


@dataclass(frozen=True)
class Band:
    """Rectangles that share one vertical extent: one table row (or title)."""

    y0: float
    y1: float
    rects: tuple[Rect, ...]


def group_rect_bands(rects: Sequence[Rect], ndigits: int) -> list[Band]:
    """Cluster rectangles by rounded (y0, y1); return bands top first.

    Rectangles thinner than 1.5 points are rules or borders and are ignored.
    """
    groups: dict[tuple[float, float], list[Rect]] = {}
    for rect in rects:
        if rect.width < _MIN_RECT_PT or rect.height < _MIN_RECT_PT:
            continue
        key = (round(rect.y0, ndigits), round(rect.y1, ndigits))
        groups.setdefault(key, []).append(rect)
    bands = [
        Band(
            min(r.y0 for r in group),
            max(r.y1 for r in group),
            tuple(sorted(group, key=lambda r: r.x0)),
        )
        for group in groups.values()
    ]
    return sorted(bands, key=lambda b: (-b.y1, -b.y0))


def band_fill(band: Band) -> tuple[float, ...] | None:
    """Return the fill of the band's leftmost rectangle."""
    return band.rects[0].fill


def band_columns(band: Band) -> tuple[tuple[float, float], ...]:
    """Return the band's column spans, left to right."""
    return tuple((r.x0, r.x1) for r in sorted(band.rects, key=lambda r: r.x0))


def band_of(cy: float, bands: Sequence[Band]) -> int | None:
    """Return the index of the band that contains height ``cy``, if any."""
    for index, band in enumerate(bands):
        if band.y0 <= cy <= band.y1:
            return index
    return None


def lines_by_band(
    lines: Sequence[Line], bands: Sequence[Band]
) -> tuple[dict[int, list[Line]], list[Line]]:
    """Bind each line to the band holding its centre; return the unbound rest."""
    bound: dict[int, list[Line]] = {}
    loose: list[Line] = []
    for line in lines:
        index = band_of(line.cy, bands)
        if index is None:
            loose.append(line)
        else:
            bound.setdefault(index, []).append(line)
    for members in bound.values():
        members.sort(key=lambda ln: -ln.cy)
    return bound, loose


def column_for_x(
    x: float, spans: Sequence[tuple[float, float]], slack: float
) -> int | None:
    """Return the column holding ``x``.

    Columns are half-open ``[x0, x1)`` and the last one is closed. If none
    holds ``x`` exactly, the first column within ``slack`` of it wins.
    """
    last = len(spans) - 1
    for index, (x0, x1) in enumerate(spans):
        if x0 <= x < x1 or (index == last and x == x1):
            return index
    for index, (x0, x1) in enumerate(spans):
        if x0 - slack <= x <= x1 + slack:
            return index
    return None


def nearest_column(x: float, spans: Sequence[tuple[float, float]]) -> int:
    """Return the column whose span is closest to ``x``."""

    def distance(span: tuple[float, float]) -> float:
        return max(span[0] - x, x - span[1], 0.0)

    return min(range(len(spans)), key=lambda i: distance(spans[i]))
