"""Groups loose text lines into paragraphs."""

from __future__ import annotations

from collections.abc import Sequence

from ._model import Line
from .document import Paragraph

_PARAGRAPH_GAP = 1.5


def paragraphs(lines: Sequence[Line], page: int, sep: str = " ") -> list[Paragraph]:
    """Join lines top to bottom; a gap over 1.5 line heights starts a new paragraph."""
    ordered = sorted(lines, key=lambda ln: -ln.cy)
    groups: list[list[Line]] = []
    for line in ordered:
        if (
            groups
            and groups[-1][-1].cy - line.cy <= _PARAGRAPH_GAP * groups[-1][-1].size
        ):
            groups[-1].append(line)
        else:
            groups.append([line])
    result: list[Paragraph] = []
    for group in groups:
        text = sep.join(ln.text for ln in group if ln.text)
        if text:
            result.append(Paragraph(page, text))
    return result
