"""Joins table rows that were split across pages."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from typing import Literal

from ._model import Row

type Mode = Literal["fill", "anchor", "none"]


def resolve_mode(
    spec_mode: str,
    pages: Sequence[Sequence[Row] | None],
    has_anchor: bool,
    anchor: int,
) -> Mode:
    """Turn the requested stitch mode into ``fill``, ``anchor`` or ``none``.

    ``auto`` picks ``anchor`` when an anchor column exists and a later page
    starts with an empty anchor cell, ``fill`` when row fills alternate on a
    page, and ``none`` otherwise (the same fill on every row proves nothing).
    """
    if spec_mode in ("fill", "anchor", "none"):
        return spec_mode  # type: ignore[return-value]
    if has_anchor:
        for number, rows in enumerate(pages):
            if number > 0 and rows and not rows[0].cells[anchor]:
                return "anchor"
    for rows in pages:
        if rows and any(a.fill != b.fill for a, b in pairwise(rows)):
            return "fill"
    return "none"


def _merge(tail: Row, part: Row, anchor: int, sep: str) -> Row:
    cells = tuple(
        sep.join(t for t in (a, b) if t)
        for a, b in zip(tail.cells, part.cells, strict=True)
    )
    same_page = tail.page == part.page
    return Row(
        part.page,
        min(tail.y0, part.y0) if same_page else part.y0,
        max(tail.y1, part.y1) if same_page else part.y1,
        tail.fill,
        cells,
        tail.lines + part.lines,
        tail.continued_from
        if tail.continued_from is not None
        else (None if same_page else tail.page),
    )


def _joins(tail: Row, row: Row, mode: Mode, anchor: int, first: bool) -> bool:
    if mode == "anchor":
        return not row.cells[anchor]
    if mode == "fill":
        return first and row.fill is not None and row.fill == tail.fill
    return False


def stitch(
    pages: Sequence[Sequence[Row] | None],
    mode: Mode,
    carry: bool,
    anchor: int,
    sep: str,
) -> list[Row]:
    """Merge rows continued across pages.

    A ``None`` page (one with no table) clears the open tail. When ``carry`` is
    false, a page whose rows all merged also clears it, so a continuation
    does not hop over a page that holds nothing new.
    """
    out: list[Row] = []
    tail: Row | None = None
    for rows in pages:
        if rows is None:
            tail = None
            continue
        merged_all = bool(rows)
        for position, row in enumerate(rows):
            if tail is not None and _joins(tail, row, mode, anchor, position == 0):
                tail = _merge(tail, row, anchor, sep)
                out[-1] = tail
            else:
                merged_all = False
                tail = row
                out.append(row)
        if merged_all and not carry:
            tail = None
    return out
