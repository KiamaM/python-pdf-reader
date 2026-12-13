"""Assigns the glyphs of a line to columns and joins the pieces of a cell."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from ._geometry import column_for_x, nearest_column
from ._model import Glyph, Line, glyph_text


def iter_runs(line: Line, max_gap: float = 0.0) -> list[list[Glyph]]:
    """Split a line into runs; a gap wider than ``max_gap`` starts a new run."""
    runs: list[list[Glyph]] = []
    for glyph in line.glyphs:
        if glyph.is_space:
            continue
        if runs and glyph.x0 - runs[-1][-1].x1 <= max_gap:
            runs[-1].append(glyph)
        else:
            runs.append([glyph])
    return runs


def glyph_column(
    prev: Glyph | None,
    prev_col: int | None,
    glyph: Glyph,
    spans: Sequence[tuple[float, float]],
    slack: float,
) -> int:
    """Pick a column for ``glyph``.

    A glyph drawn by the same text-show operation as the previous one stays in
    that column, so text that overflows its cell is not split. Otherwise the
    glyph centre decides, and a glyph outside every span goes to the nearest.
    """
    if prev is not None and prev_col is not None and prev.segment == glyph.segment:
        return prev_col
    found = column_for_x(glyph.cx, spans, slack)
    return found if found is not None else nearest_column(glyph.cx, spans)


def assign_glyphs(
    line: Line, spans: Sequence[tuple[float, float]], slack: float
) -> dict[int, list[Glyph]]:
    """Group the glyphs of one line by column index."""
    cells: dict[int, list[Glyph]] = {}
    prev: Glyph | None = None
    prev_col: int | None = None
    for glyph in line.glyphs:
        col = glyph_column(prev, prev_col, glyph, spans, slack)
        cells.setdefault(col, []).append(glyph)
        prev, prev_col = glyph, col
    return cells


def assign_line(
    line: Line, spans: Sequence[tuple[float, float]], slack: float
) -> dict[int, str]:
    """Return the text of one line per column index, non-empty cells only."""
    texts = {c: glyph_text(g) for c, g in assign_glyphs(line, spans, slack).items()}
    return {c: t for c, t in texts.items() if t}


def join_fragments(frags: Iterable[tuple[int, float, str]], sep: str) -> str:
    """Join ``(line_index, x0, text)`` fragments: top line first, then left to right."""
    ordered = sorted(frags, key=lambda f: (f[0], f[1]))
    return sep.join(text for _, _, text in ordered if text)


def row_cells(
    lines_top_first: Sequence[Line],
    spans: Sequence[tuple[float, float]],
    slack: float,
    sep: str,
) -> tuple[str, ...]:
    """Build the cell texts of one row from its lines."""
    frags: dict[int, list[tuple[int, float, str]]] = {}
    for line_index, line in enumerate(lines_top_first):
        for col, glyphs in assign_glyphs(line, spans, slack).items():
            text = glyph_text(glyphs)
            if text:
                x0 = min(g.x0 for g in glyphs)
                frags.setdefault(col, []).append((line_index, x0, text))
    return tuple(join_fragments(frags.get(i, ()), sep) for i in range(len(spans)))
