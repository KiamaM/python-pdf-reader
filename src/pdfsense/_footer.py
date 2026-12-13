"""Finds page footers (and running page headers) so they can be removed."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from ._model import Glyph, Line, Page, glyph_text
from .options import FooterSpec

_ZONE = 0.1


@dataclass(frozen=True)
class PageContext:
    """What the footer rule needs to know about one page's table layout.

    ``floor`` is the height of the lowest table row; ``None`` means derive it
    from the page's own text. ``origins`` are the left edges of the columns.
    ``bands`` are the ``(bottom, top)`` heights of the table's row bands, top first.
    """

    floor: float | None
    origins: tuple[float, ...]
    bands: tuple[tuple[float, float], ...] = ()


@dataclass(frozen=True)
class _PageFooter:
    segments: frozenset[int]
    baselines: frozenset[float]


def _compile(pattern: str | re.Pattern[str]) -> re.Pattern[str]:
    return pattern if isinstance(pattern, re.Pattern) else re.compile(pattern)


def _matches(text: str, patterns: Sequence[re.Pattern[str]]) -> bool:
    variants = (text, " ".join(text.split()), "".join(text.split()))
    return any(p.search(v) for p in patterns for v in variants)


def _pattern_segments(page: Page, patterns: Sequence[re.Pattern[str]]) -> set[int]:
    found: set[int] = set()
    for line in page.lines:
        left = []
        for seg, glyphs in line.segments():
            if _matches(glyph_text(glyphs), patterns):
                found.add(seg)
            else:
                left.append((seg, glyphs))
        if len(left) > 1:
            joined = " ".join(glyph_text(g) for _, g in left)
            if _matches(joined, patterns):
                found.update(seg for seg, _ in left)
    return found


def _asymmetry(line: Line, width: float) -> float:
    return abs(line.x0 - (width - line.x1))


def centred_tolerance(values: Sequence[float], slack: float) -> float:
    """Pick the cut between centred and off-centre lines from the page's own values.

    Values at or below ``slack`` form the near cluster, the rest the far
    cluster; the cut is midway between them, or ``slack`` when one is empty.
    """
    near = [v for v in values if v <= slack]
    far = [v for v in values if v > slack]
    if near and far:
        return (max(near) + min(far)) / 2
    return slack


def is_footer_line(
    line: Line,
    width: float,
    floor: float,
    origins: Sequence[float],
    tol: float,
    slack: float,
) -> bool:
    """Return whether a line is centred, below ``floor`` and not at a column origin."""
    if line.cy >= floor:
        return False
    if _asymmetry(line, width) > tol:
        return False
    return not any(abs(line.x0 - o) <= slack for o in origins)


def _geometric_segments(
    pages: Sequence[Page],
    contexts: Sequence[PageContext],
    slack: float,
    override: float | None,
) -> list[set[int]]:
    values: list[float] = []
    for page, ctx in zip(pages, contexts, strict=True):
        for line in page.lines:
            if ctx.floor is None or line.cy < ctx.floor:
                values.append(_asymmetry(line, page.width))
    tol = override if override is not None else centred_tolerance(values, slack)
    result: list[set[int]] = []
    for page, ctx in zip(pages, contexts, strict=True):
        floor = ctx.floor
        if floor is None:
            off = [ln.cy for ln in page.lines if _asymmetry(ln, page.width) > tol]
            floor = min(off) if off else float("-inf")
        found: set[int] = set()
        for line in page.lines:
            if is_footer_line(line, page.width, floor, ctx.origins, tol, slack):
                found.update(seg for seg, _ in line.segments())
        result.append(found)
    return result


def _in_zone(page: Page, cy: float) -> bool:
    return cy < _ZONE * page.height or cy > (1 - _ZONE) * page.height


@dataclass(frozen=True)
class _Run:
    """Neighbouring text pieces of one size on one line, read as one phrase."""

    segs: frozenset[int]
    text: str
    cy: float
    size: float
    bound: bool
    first: bool


@dataclass(frozen=True)
class _Piece:
    x0: float
    x1: float
    seg: int
    text: str
    ink: tuple[Glyph, ...]


Bands = Sequence[tuple[float, float]]


def _make_run(group: Sequence[_Piece], size: float, bands: Bands, slack: float) -> _Run:
    ink = [g for piece in group for g in piece.ink]
    cy = sum(g.cy for g in ink) / len(ink)
    hits = [i for i, (lo, hi) in enumerate(bands) if lo - slack <= cy <= hi + slack]
    return _Run(
        frozenset(piece.seg for piece in group),
        " ".join(piece.text for piece in group),
        cy,
        size,
        bool(hits),
        0 in hits,
    )


def _line_pieces(line: Line) -> dict[float, list[_Piece]]:
    by_size: dict[float, list[_Piece]] = {}
    for seg, glyphs in line.segments():
        ink = tuple(g for g in glyphs if not g.is_space)
        if not ink:
            continue
        size = round(max(g.size for g in ink), 1)
        piece = _Piece(
            min(g.x0 for g in ink),
            max(g.x1 for g in ink),
            seg,
            glyph_text(glyphs),
            ink,
        )
        by_size.setdefault(size, []).append(piece)
    return by_size


def _chain(pieces: Sequence[_Piece], size: float) -> list[list[_Piece]]:
    """Group pieces left to right while the gap to the one before is at most an em."""
    groups: list[list[_Piece]] = []
    right = 0.0
    for piece in sorted(pieces, key=lambda p: p.x0):
        if groups and piece.x0 - right <= size:
            groups[-1].append(piece)
            right = max(right, piece.x1)
        else:
            groups.append([piece])
            right = piece.x1
    return groups


def _page_runs(page: Page, ctx: PageContext, slack: float) -> list[_Run]:
    """Chain each line's text pieces of one size into runs."""
    return [
        _make_run(group, size, ctx.bands, slack)
        for line in page.lines
        for size, pieces in _line_pieces(line).items()
        for group in _chain(pieces, size)
    ]


def _normal(text: str) -> str:
    return re.sub(r"\d+", "#", " ".join(text.split()))


def _key(run: _Run) -> tuple[str, int]:
    return (_normal(run.text), round(run.cy))


def _bottom(page: Page, run: _Run) -> bool:
    return run.cy < _ZONE * page.height


def _repeated_segments(
    pages: Sequence[Page], runs: Sequence[Sequence[_Run]], min_pages: int
) -> list[set[int]]:
    """Find margin text that repeats at the same height on enough pages.

    Table content is never a candidate: a run inside a table band whose size is
    one the table itself uses. Digits are ignored when comparing, so "Page 1 of
    3" and "Page 2 of 3" are the same text. Text of the same size on the same
    bottom baseline as a repeated run goes too, whatever its words.
    """
    table_sizes = {
        r.size
        for page, rs in zip(pages, runs, strict=True)
        for r in rs
        if r.bound and (r.first or not _in_zone(page, r.cy))
    }
    cands = [
        [
            r
            for r in rs
            if _in_zone(page, r.cy) and not (r.bound and r.size in table_sizes)
        ]
        for page, rs in zip(pages, runs, strict=True)
    ]
    seen: dict[tuple[str, int], set[int]] = {}
    for page, rs in zip(pages, cands, strict=True):
        for r in rs:
            seen.setdefault(_key(r), set()).add(page.index)
    result = [
        {s for r in rs if len(seen[_key(r)]) >= min_pages for s in r.segs}
        for rs in cands
    ]
    where: dict[tuple[int, float], set[int]] = {}
    for page, rs in zip(pages, cands, strict=True):
        for r in rs:
            if _bottom(page, r) and len(seen[_key(r)]) >= min_pages:
                where.setdefault((round(r.cy), r.size), set()).add(page.index)
    keep = {pair for pair, on in where.items() if len(on) >= min_pages}
    for page, rs, found in zip(pages, cands, result, strict=True):
        for r in rs:
            if _bottom(page, r) and (round(r.cy), r.size) in keep:
                found.update(r.segs)
    return result


def detect(
    pages: Sequence[Page],
    contexts: Sequence[PageContext],
    spec: FooterSpec,
    slack: float,
    centred_override: float | None,
) -> list[_PageFooter]:
    """Return, for each page, the footer segments and footer baselines."""
    marked: list[set[int]] = [set() for _ in pages]
    patterns = [_compile(p) for p in spec.patterns]
    if patterns:
        for found, page in zip(marked, pages, strict=True):
            found |= _pattern_segments(page, patterns)
    if spec.geometric:
        geo = _geometric_segments(pages, contexts, slack, centred_override)
        for found, extra in zip(marked, geo, strict=True):
            found |= extra
    if spec.repeated and len(pages) >= spec.min_pages:
        runs = [
            _page_runs(page, ctx, slack)
            for page, ctx in zip(pages, contexts, strict=True)
        ]
        repeated = _repeated_segments(pages, runs, spec.min_pages)
        for found, extra in zip(marked, repeated, strict=True):
            found |= extra
    result: list[_PageFooter] = []
    for page, found in zip(pages, marked, strict=True):
        here = {
            float(round(line.cy))
            for line in page.lines
            if any(seg in found for seg, _ in line.segments())
        }
        result.append(_PageFooter(frozenset(found), frozenset(here)))
    return result


def strip_footer_glyphs(
    lines: Sequence[Line], footer: _PageFooter, glyphs_only: bool
) -> tuple[Line, ...]:
    """Remove footer text from a page's lines.

    With ``glyphs_only`` only the footer's own glyphs go, so data printed over
    a footer survives; otherwise every line that holds footer text is dropped.
    Lines left with no visible glyph are dropped either way.
    """
    kept: list[Line] = []
    for line in lines:
        if glyphs_only:
            glyphs = tuple(g for g in line.glyphs if g.segment not in footer.segments)
        elif any(g.segment in footer.segments for g in line.glyphs):
            continue
        else:
            glyphs = line.glyphs
        if any(not g.is_space for g in glyphs):
            kept.append(Line(glyphs))
    return tuple(kept)
