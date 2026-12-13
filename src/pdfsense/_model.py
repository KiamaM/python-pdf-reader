"""Internal geometry and row types shared by the reading stages."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property

_SPACE_GAP = 0.25


@dataclass(frozen=True)
class Rect:
    """A filled rectangle in page coordinates (origin bottom left)."""

    x0: float
    y0: float
    x1: float
    y1: float
    fill: tuple[float, ...] | None

    @property
    def right(self) -> float:
        return self.x1

    @property
    def top(self) -> float:
        return self.y1

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0


@dataclass(frozen=True)
class Glyph:
    """One character with its box, size and text-show segment number."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    segment: int

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def is_space(self) -> bool:
        return self.text.strip() == ""


def glyph_text(glyphs: Iterable[Glyph]) -> str:
    """Join glyphs left to right, adding a space across a visible gap."""
    ordered = sorted(glyphs, key=lambda g: g.x0)
    out: list[str] = []
    prev: Glyph | None = None
    for glyph in ordered:
        if (
            prev is not None
            and not prev.is_space
            and not glyph.is_space
            and glyph.x0 - prev.x1 > _SPACE_GAP * max(prev.size, glyph.size)
        ):
            out.append(" ")
        out.append(glyph.text)
        prev = glyph
    return "".join(out).strip()


@dataclass(frozen=True)
class Line:
    """Glyphs that share one baseline, ordered left to right."""

    glyphs: tuple[Glyph, ...]

    @cached_property
    def _ink(self) -> tuple[Glyph, ...]:
        return tuple(g for g in self.glyphs if not g.is_space) or self.glyphs

    @cached_property
    def x0(self) -> float:
        return min(g.x0 for g in self._ink)

    @cached_property
    def x1(self) -> float:
        return max(g.x1 for g in self._ink)

    @cached_property
    def y0(self) -> float:
        return min(g.y0 for g in self._ink)

    @cached_property
    def y1(self) -> float:
        return max(g.y1 for g in self._ink)

    @cached_property
    def cy(self) -> float:
        return sum(g.cy for g in self._ink) / len(self._ink)

    @cached_property
    def size(self) -> float:
        return max(g.size for g in self._ink)

    @cached_property
    def text(self) -> str:
        return glyph_text(self.glyphs)

    def segments(self) -> list[tuple[int, tuple[Glyph, ...]]]:
        """Return the glyphs grouped by text-show segment, left to right."""
        grouped: dict[int, list[Glyph]] = {}
        for glyph in self.glyphs:
            grouped.setdefault(glyph.segment, []).append(glyph)
        pairs = [(seg, tuple(gs)) for seg, gs in grouped.items()]
        return sorted(pairs, key=lambda p: min(g.x0 for g in p[1]))


@dataclass(frozen=True)
class Page:
    """One page: its size, filled rectangles and text lines."""

    index: int
    width: float
    height: float
    rects: tuple[Rect, ...]
    lines: tuple[Line, ...]


@dataclass(frozen=True)
class Row:
    """One table row before it is made public."""

    page: int
    y0: float
    y1: float
    fill: tuple[float, ...] | None
    cells: tuple[str, ...]
    lines: tuple[str, ...]
    continued_from: int | None = None


@dataclass(frozen=True)
class Chunk:
    """The rows of one table found on one page."""

    page: int
    rows: tuple[Row, ...]
    spans: tuple[tuple[float, float], ...]
    grid: str
    headerless: bool = False
