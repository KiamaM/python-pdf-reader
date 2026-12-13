"""Reads a page that draws its table as filled cell rectangles."""

from __future__ import annotations

from collections.abc import Sequence

from ._columns import row_cells
from ._geometry import Band, band_columns, band_fill, lines_by_band
from ._header import leading_title_count
from ._model import Chunk, Line, Page, Row
from ._paragraphs import paragraphs
from .document import Paragraph
from .errors import ColumnMismatchError
from .options import ReadOptions, resolve_columns


def _nearest(cy: float, bands: Sequence[Band]) -> int:
    return min(
        range(len(bands)), key=lambda i: abs(cy - (bands[i].y0 + bands[i].y1) / 2)
    )


def page_items(
    page: Page, bands: Sequence[Band], lines: Sequence[Line], options: ReadOptions
) -> tuple[list[Paragraph | Chunk], int]:
    """Return the page's paragraphs and table chunk, top first, and a title count.

    The count is how many leading paragraphs come only from title bands; it is 0
    when loose text above the table is mixed in.
    """
    if not bands:
        return list(paragraphs(lines, page.index, options.line_join)), 0
    slack = options.tolerances.edge_slack_pt
    title_n = leading_title_count(
        [len(b.rects) for b in bands], options.skip_title_band
    )
    table_bands = list(bands[title_n:])
    widths = {len(b.rects) for b in table_bands}
    if len(widths) > 1:
        raise ColumnMismatchError(
            f"page {page.index}: table rows have differing column counts {sorted(widths)}"
        )
    expected = resolve_columns(options)
    count = widths.pop()
    if expected is not None and len(expected) != count:
        raise ColumnMismatchError(
            f"page {page.index}: found {count} columns, expected {len(expected)}"
        )
    bound, loose = lines_by_band(lines, bands)
    pre: list[Line] = [ln for i in range(title_n) for ln in bound.get(i, [])]
    titled = len(pre)
    post: list[Line] = []
    top, bottom = table_bands[0].y1, table_bands[-1].y0
    members: dict[int, list[Line]] = {
        i: list(bound.get(i + title_n, [])) for i in range(len(table_bands))
    }
    for line in loose:
        if line.cy > top:
            pre.append(line)
        elif line.cy < bottom:
            post.append(line)
        else:
            members[_nearest(line.cy, table_bands)].append(line)
    rows: list[Row] = []
    for index, band in enumerate(table_bands):
        ordered = sorted(members[index], key=lambda ln: -ln.cy)
        cells = row_cells(ordered, band_columns(band), slack, options.line_join)
        if any(cells):
            rows.append(
                Row(
                    page.index,
                    band.y0,
                    band.y1,
                    band_fill(band),
                    cells,
                    tuple(ln.text for ln in ordered),
                )
            )
    head = paragraphs(pre, page.index, options.line_join)
    titles = len(head) if len(pre) == titled else 0
    items: list[Paragraph | Chunk] = list(head)
    if rows:
        items.append(
            Chunk(page.index, tuple(rows), band_columns(table_bands[0]), "cells")
        )
    items.extend(paragraphs(post, page.index, options.line_join))
    return items, titles
