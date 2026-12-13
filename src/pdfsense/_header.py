"""Header matching and title-band detection."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from .errors import HeaderMismatchError


def _collapse_ws(text: str) -> str:
    """Remove all whitespace and fold case, for label comparison."""
    return "".join(text.split()).casefold()


def matches_labels(
    cells: Sequence[str], labels: Sequence[str], mode: Literal["exact", "majority"]
) -> bool:
    """Return whether a row's cells match the expected header labels.

    ``exact`` needs every cell to equal its label; ``majority`` needs equal
    length and more than half of the cells to equal their labels.
    """
    if len(cells) != len(labels):
        return False
    same = sum(
        1
        for c, lab in zip(cells, labels, strict=True)
        if _collapse_ws(c) == _collapse_ws(lab)
    )
    if mode == "majority":
        return same * 2 > len(labels)
    return same == len(labels)


def check_header(cells: Sequence[str], labels: Sequence[str]) -> None:
    """Raise ``HeaderMismatchError`` naming both rows when they differ."""
    if not matches_labels(cells, labels, "exact"):
        raise HeaderMismatchError(
            f"header row {list(cells)!r} does not match expected {list(labels)!r}"
        )


def leading_title_count(counts: Sequence[int], skip: bool) -> int:
    """Return how many leading one-rect bands are titles.

    The titles are the bands before the first band with two or more rects.
    A table with no such band (one column) has no title band.
    """
    if not skip:
        return 0
    for index, count in enumerate(counts):
        if count >= 2:
            return index
    return 0
