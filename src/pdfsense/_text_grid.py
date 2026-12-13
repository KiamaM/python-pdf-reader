"""Reads pages whose table has no drawn cells: columns come from the text itself."""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import pairwise

from ._columns import assign_line, iter_runs
from ._header import _collapse_ws
from ._model import Chunk, Line, Page, Row
from ._paragraphs import paragraphs
from .document import Paragraph
from .options import Column, ReadOptions, resolve_columns

Spans = tuple[tuple[float, float], ...]

_ROW_GAP_FACTOR = 0.5
_GUTTER_FACTOR = 1.5
_BLOCK_GAP_FACTOR = 1.5
_GUTTER_SHARE = 0.6
_MIN_TABLE_ROWS = 3


@dataclass
class _Record:
    cells: dict[int, list[str]] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    y0: float = 0.0
    y1: float = 0.0


def _visual_rows(lines: Sequence[Line], row_gap: float) -> list[Line]:
    rows: list[list[Line]] = []
    for line in sorted(lines, key=lambda ln: -ln.cy):
        if rows and rows[-1][-1].cy - line.cy <= row_gap:
            rows[-1].append(line)
        else:
            rows.append([line])
    merged: list[Line] = []
    for group in rows:
        if len(group) == 1:
            merged.append(group[0])
        else:
            glyphs = sorted((g for ln in group for g in ln.glyphs), key=lambda g: g.x0)
            merged.append(Line(tuple(glyphs)))
    return merged


def table_regions(rows: Sequence[Line]) -> list[list[Line]]:
    blocks: list[list[Line]] = []
    for row in rows:
        if (
            blocks
            and blocks[-1][-1].cy - row.cy <= _BLOCK_GAP_FACTOR * blocks[-1][-1].size
        ):
            blocks[-1].append(row)
        else:
            blocks.append([row])
    return blocks


def infer_columns(rows: Sequence[Line], gutter: float) -> Spans | None:
    """Find column spans from vertical channels of white space shared by the rows.

    A channel is a stretch of x wider than ``gutter`` that is a wide gap on at
    least 60% of the rows. Columns tile the inked width, cut at channel
    midpoints. Returns ``None`` when there are fewer than two columns.
    """
    gaps: list[list[tuple[float, float]]] = []
    for line in rows:
        runs = iter_runs(line, gutter)
        gaps.append(
            [
                (max(g.x1 for g in runs[i]), min(g.x0 for g in runs[i + 1]))
                for i in range(len(runs) - 1)
            ]
        )
    points = sorted({p for line_gaps in gaps for gap in line_gaps for p in gap})
    hits: list[tuple[float, float]] = []
    for left, right in pairwise(points):
        covering = sum(
            1
            for line_gaps in gaps
            if any(a <= left and right <= b for a, b in line_gaps)
        )
        if covering >= _GUTTER_SHARE * len(rows):
            if hits and hits[-1][1] == left:
                hits[-1] = (hits[-1][0], right)
            else:
                hits.append((left, right))
    channels = [(a, b) for a, b in hits if b - a > gutter]
    ink0 = min(ln.x0 for ln in rows)
    ink1 = max(ln.x1 for ln in rows)
    cuts = [(a + b) / 2 for a, b in channels if ink0 < (a + b) / 2 < ink1]
    if not cuts:
        return None
    edges = [ink0, *cuts, ink1]
    return tuple(pairwise(edges))


def _label_spans(
    row: Line, labels: Sequence[str], width: float, gutter: float
) -> Spans | None:
    chars: list[tuple[str, float]] = []
    for glyph in row.glyphs:
        if glyph.is_space:
            continue
        for ch in glyph.text:
            chars.extend((c, glyph.x0) for c in ch.casefold() if not c.isspace())
    starts: list[float] = []
    index = 0
    for label in labels:
        if index >= len(chars):
            return None
        starts.append(chars[index][1])
        index += len(_collapse_ws(label))
    cuts = [s - gutter / 2 for s in starts[1:]]
    edges = [0.0, *cuts, width]
    return tuple(pairwise(edges))


def _find_header(
    rows: Sequence[Line],
    columns: Sequence[Column],
    width: float,
    slack: float,
    gutter: float,
) -> tuple[int, Spans] | None:
    labels = [c.name for c in columns]
    fixed: Spans = tuple(
        (c.x0, c.x1) for c in columns if c.x0 is not None and c.x1 is not None
    )
    if len(fixed) == len(columns):
        for index, row in enumerate(rows):
            found = assign_line(row, fixed, slack)
            texts = [found.get(i, "") for i in range(len(columns))]
            if all(
                _collapse_ws(t) == _collapse_ws(lab)
                for t, lab in zip(texts, labels, strict=True)
            ):
                return index, fixed
        return None
    target = "".join(_collapse_ws(lab) for lab in labels)
    for index, row in enumerate(rows):
        if _collapse_ws(row.text) == target:
            spans = _label_spans(row, labels, width, gutter)
            if spans is not None:
                return index, spans
    return None


def _records(
    rows: Sequence[Line],
    spans: Spans,
    slack: float,
    sep: str,
    anchor: int,
    page: int,
    header_first: bool,
) -> list[Row]:
    records: list[_Record] = []
    current: _Record | None = None
    for position, line in enumerate(rows):
        cells = assign_line(line, spans, slack)
        starts = (
            current is None
            or bool(cells.get(anchor))
            or (header_first and position == 1)
        )
        if current is None or starts:
            current = _Record(y0=line.y0, y1=line.y1)
            records.append(current)
        current.y0 = min(current.y0, line.y0)
        current.y1 = max(current.y1, line.y1)
        current.lines.append(line.text)
        for col, text in cells.items():
            current.cells.setdefault(col, []).append(text)
    return [
        Row(
            page,
            rec.y0,
            rec.y1,
            None,
            tuple(sep.join(rec.cells.get(i, [])) for i in range(len(spans))),
            tuple(rec.lines),
        )
        for rec in records
    ]


def _derive(lines: Sequence[Line], options: ReadOptions) -> tuple[float, float]:
    tol = options.tolerances
    sizes = [ln.size for ln in lines]
    widths = [g.x1 - g.x0 for ln in lines for g in ln.glyphs if not g.is_space]
    row_gap = tol.row_gap_pt or _ROW_GAP_FACTOR * statistics.median(sizes)
    gutter = tol.gutter_pt or _GUTTER_FACTOR * statistics.median(widths or sizes)
    return row_gap, gutter


def page_items(
    page: Page,
    lines: Sequence[Line],
    options: ReadOptions,
    prior_spans: Spans | None,
) -> tuple[list[Paragraph | Chunk], Spans | None]:
    """Return the paragraphs and table chunks of one page, and the spans to carry on."""
    if not lines:
        return [], prior_spans
    slack = options.tolerances.edge_slack_pt
    sep = options.line_join
    row_gap, gutter = _derive(lines, options)
    blocks = table_regions(_visual_rows(lines, row_gap))
    columns = resolve_columns(options)
    items: list[Paragraph | Chunk] = []
    carry = prior_spans
    for number, block in enumerate(blocks):
        if columns is None:
            spans = (
                infer_columns(block, gutter) if len(block) >= _MIN_TABLE_ROWS else None
            )
            if spans is None:
                items.extend(paragraphs(block, page.index, sep))
                continue
            rows = _records(block, spans, slack, sep, 0, page.index, True)
            items.append(Chunk(page.index, tuple(rows), spans, "text"))
            carry = spans
            continue
        anchor = next((i for i, c in enumerate(columns) if c.anchor), 0)
        found = _find_header(block, columns, page.width, slack, gutter)
        if found is not None:
            start, spans = found
            items.extend(paragraphs(block[:start], page.index, sep))
            rows = _records(block[start:], spans, slack, sep, anchor, page.index, True)
            items.append(Chunk(page.index, tuple(rows), spans, "text"))
            carry = spans
        elif number == 0 and carry is not None:
            rows = _records(block, carry, slack, sep, anchor, page.index, False)
            items.append(Chunk(page.index, tuple(rows), carry, "text", headerless=True))
        else:
            items.extend(paragraphs(block, page.index, sep))
    return items, carry
