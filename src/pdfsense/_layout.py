"""Reads a PDF with pdfminer and turns each page into glyphs, rectangles and lines."""

from __future__ import annotations

import io
import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, BinaryIO

from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LAParams, LTChar, LTContainer, LTRect
from pdfminer.pdfdocument import PDFDocument
from pdfminer.pdfexceptions import PDFException
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfparser import PDFParser
from pdfminer.psexceptions import PSException

from ._model import Glyph, Line, Page, Rect
from .errors import PdfReadError

if TYPE_CHECKING:
    from pdfminer.layout import LTItem
    from pdfminer.pdfcolor import PDFColorSpace
    from pdfminer.pdfdevice import PDFTextSeq
    from pdfminer.pdffont import PDFFont
    from pdfminer.pdfinterp import PDFGraphicState, PDFTextState
    from pdfminer.utils import Matrix

type Source = str | os.PathLike[str] | bytes | BinaryIO

_LINE_TOL = 0.25
_PDFMINER_ERRORS = (
    PSException,
    PDFException,
    AssertionError,
    KeyError,
    IndexError,
    TypeError,
    ValueError,
)


class _SegmentAggregator(PDFPageAggregator):
    """Collects page items and remembers which text-show operation drew each char.

    All state lives on the instance, so separate reads never share anything.
    """

    def __init__(self, rsrcmgr: PDFResourceManager, undefined_glyph: str) -> None:
        # all_texts keeps text that sits inside figures; detect_vertical=False
        # keeps a wrapped first glyph on its own horizontal line.
        super().__init__(
            rsrcmgr, laparams=LAParams(all_texts=True, detect_vertical=False)
        )
        self._undefined_glyph = undefined_glyph
        self._segment = 0
        self._segments: dict[int, int] = {}

    def render_string(
        self,
        textstate: PDFTextState,
        seq: PDFTextSeq,
        ncs: PDFColorSpace,
        graphicstate: PDFGraphicState,
    ) -> None:
        self._segment += 1
        super().render_string(textstate, seq, ncs, graphicstate)

    def render_char(
        self,
        matrix: Matrix,
        font: PDFFont,
        fontsize: float,
        scaling: float,
        rise: float,
        cid: int,
        ncs: PDFColorSpace,
        graphicstate: PDFGraphicState,
    ) -> float:
        advance = super().render_char(
            matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate
        )
        self._segments[id(self.cur_item._objs[-1])] = self._segment
        return advance

    def handle_undefined_char(self, font: PDFFont, cid: int) -> str:
        return self._undefined_glyph.format(cid=cid)

    def take_segments(self) -> dict[int, int]:
        """Return the char-to-segment map for the finished page and reset it."""
        taken = dict(self._segments)
        self._segments.clear()
        return taken


def _fill_of(rect: LTRect) -> tuple[float, ...] | None:
    colour: Any = rect.non_stroking_color
    if colour is None:
        return None
    if isinstance(colour, (int, float)):
        return (float(colour),)
    try:
        return tuple(float(c) for c in colour)
    except (TypeError, ValueError):
        return None


def _collect(
    item: LTItem,
    segments: dict[int, int],
    glyphs: list[Glyph],
    rects: list[Rect],
) -> None:
    if isinstance(item, LTChar):
        text = item.get_text()
        if text:
            glyphs.append(
                Glyph(
                    text,
                    item.x0,
                    item.y0,
                    item.x1,
                    item.y1,
                    item.size,
                    segments.get(id(item), 0),
                )
            )
    elif isinstance(item, LTRect):
        if item.fill:
            rects.append(Rect(item.x0, item.y0, item.x1, item.y1, _fill_of(item)))
    elif isinstance(item, LTContainer):
        for child in item:
            _collect(child, segments, glyphs, rects)


def build_lines(glyphs: list[Glyph]) -> tuple[Line, ...]:
    """Group glyphs into lines by vertical centre, top line first."""
    ordered = sorted(glyphs, key=lambda g: (-g.cy, g.x0))
    groups: list[list[Glyph]] = []
    for glyph in ordered:
        if groups:
            ref = groups[-1][0]
            if abs(glyph.cy - ref.cy) <= _LINE_TOL * ref.size:
                groups[-1].append(glyph)
                continue
        groups.append([glyph])
    lines: list[Line] = []
    for group in groups:
        if all(g.is_space for g in group):
            continue
        lines.append(Line(tuple(sorted(group, key=lambda g: g.x0))))
    return tuple(lines)


@contextmanager
def _open(source: Source) -> Iterator[BinaryIO]:
    if isinstance(source, (bytes, bytearray)):
        yield io.BytesIO(bytes(source))
    elif isinstance(source, (str, os.PathLike)):
        with open(source, "rb") as handle:
            yield handle
    elif hasattr(source, "read"):
        yield source
    else:
        raise TypeError(
            "source must be a path, bytes or a binary file object, "
            f"not {type(source).__name__}"
        )


def load_pages(
    source: Source,
    pages: Sequence[int] | None,
    password: str,
    undefined_glyph: str,
) -> tuple[list[Page], int]:
    """Read the chosen zero-based pages; return them and the number read."""
    wanted = None if pages is None else frozenset(pages)
    result: list[Page] = []
    with _open(source) as stream:
        try:
            document = PDFDocument(PDFParser(stream), password=password)
            manager = PDFResourceManager()
            device = _SegmentAggregator(manager, undefined_glyph)
            interpreter = PDFPageInterpreter(manager, device)
            for index, page in enumerate(PDFPage.create_pages(document)):
                if wanted is not None and index not in wanted:
                    continue
                interpreter.process_page(page)
                layout = device.get_result()
                glyphs: list[Glyph] = []
                rects: list[Rect] = []
                _collect(layout, device.take_segments(), glyphs, rects)
                result.append(
                    Page(
                        index,
                        layout.width,
                        layout.height,
                        tuple(rects),
                        build_lines(glyphs),
                    )
                )
        except _PDFMINER_ERRORS as exc:
            raise PdfReadError(f"cannot read PDF: {exc}") from exc
    return result, len(result)
