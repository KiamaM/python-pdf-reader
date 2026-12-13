"""Finds page footers (and running page headers) so they can be removed."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from ._model import Line, Page, glyph_text
from .options import FooterSpec

_ZONE = 0.1


@dataclass(frozen=True)
class PageContext:
    """What the footer rule needs to know about one page's table layout.

    ``floor`` is the height of the lowest table row; ``None`` means derive it
    from the page's own text. ``origins`` are the left edges of the columns.
    """

    floor: float | None
    origins: tuple[float, ...]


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


def repeated_lines(pages: Sequence[Page], min_pages: int) -> list[frozenset[int]]:
    """Find text that repeats at the same height in the page margins.

    A segment counts once per page; digits are ignored when comparing, so
    "Page 1 of 3" and "Page 2 of 3" are the same text.
    """
    seen: dict[tuple[str, float], set[int]] = {}
    for page in pages:
        for line in page.lines:
            if not _in_zone(page, line.cy):
                continue
            for _, glyphs in line.segments():
                text = re.sub(r"\d+", "#", " ".join(glyph_text(glyphs).split()))
                seen.setdefault((text, round(line.cy)), set()).add(page.index)
    keep = {key for key, where in seen.items() if len(where) >= min_pages}
    result: list[frozenset[int]] = []
    for page in pages:
        segs: set[int] = set()
        for line in page.lines:
            if not _in_zone(page, line.cy):
                continue
            for seg, glyphs in line.segments():
                text = re.sub(r"\d+", "#", " ".join(glyph_text(glyphs).split()))
                if (text, round(line.cy)) in keep:
                    segs.add(seg)
        result.append(frozenset(segs))
    return result


def repeated_footer_lines(
    pages: Sequence[Page], marked: Sequence[set[int]], min_pages: int
) -> frozenset[float]:
    """Return bottom-margin baselines that carry a footer on enough pages."""
    where: dict[float, set[int]] = {}
    for page, segs in zip(pages, marked, strict=True):
        for line in page.lines:
            if page.height * _ZONE > line.cy and any(
                seg in segs for seg, _ in line.segments()
            ):
                where.setdefault(float(round(line.cy)), set()).add(page.index)
    return frozenset(b for b, w in where.items() if len(w) >= min_pages)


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
        for found, extra in zip(
            marked, repeated_lines(pages, spec.min_pages), strict=True
        ):
            found |= extra
    baselines = repeated_footer_lines(pages, marked, spec.min_pages)
    result: list[_PageFooter] = []
    for page, found in zip(pages, marked, strict=True):
        here: set[float] = set()
        for line in page.lines:
            row = float(round(line.cy))
            if row in baselines and page.height * _ZONE > line.cy:
                found.update(seg for seg, _ in line.segments())
            if any(seg in found for seg, _ in line.segments()):
                here.add(row)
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
