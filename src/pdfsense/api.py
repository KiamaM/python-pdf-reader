"""The public entry points: ``read_pdf`` and ``read_table``."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from . import _cells, _footer, _stitch, _text_grid
from ._geometry import group_rect_bands
from ._header import _collapse_ws, check_header, leading_title_count, matches_labels
from ._layout import Source, load_pages
from ._model import Chunk, Page, Row
from .document import Document, Paragraph, RowTrace, Table
from .errors import ColumnMismatchError, TableCountError
from .options import ReadOptions, resolve_columns

__all__ = ["Source", "read_pdf", "read_table"]


class _Assembler:
    """Collects page items into paragraphs and tables, in reading order."""

    def __init__(self, options: ReadOptions) -> None:
        self._options = options
        self._columns = resolve_columns(options)
        self._labels = [c.name for c in self._columns] if self._columns else None
        self._anchor = 0
        if self._columns:
            self._anchor = next((i for i, c in enumerate(self._columns) if c.anchor), 0)
        self._explicit_anchor = (
            any(c.anchor for c in self._columns) if self._columns else False
        )
        self.blocks: list[Paragraph | Table] = []
        self._names: tuple[str, ...] = ()
        self._reference: tuple[str, ...] | None = None
        self._parts: list[tuple[int, list[Row]]] = []
        self._width = 0
        self._open = False
        self._grid = ""

    def _mode(self) -> str:
        return self._options.header.match

    def _same(self, cells: Sequence[str], labels: Sequence[str]) -> bool:
        kind = "majority" if self._mode() == "majority" else "exact"
        return matches_labels(cells, labels, kind)

    def _start(self, chunk: Chunk) -> None:
        rows = list(chunk.rows)
        width = len(chunk.spans)
        mode = self._mode()
        if self._labels is not None:
            if len(self._labels) != width:
                raise ColumnMismatchError(
                    f"page {chunk.page}: found {width} columns, expected {len(self._labels)}"
                )
            self._names = tuple(self._labels)
            self._reference = self._names
            if not chunk.headerless and mode != "none":
                if mode == "majority":
                    if not self._same(rows[0].cells, self._labels):
                        check_header(rows[0].cells, self._labels)
                else:
                    check_header(rows[0].cells, self._labels)
                rows = rows[1:]
        elif mode == "none":
            self._names = ("",) * width
            self._reference = None
        else:
            self._names = rows[0].cells
            self._reference = rows[0].cells
            rows = rows[1:]
        self._open = True
        self._width = width
        self._grid = chunk.grid
        self._parts = [(chunk.page, rows)]

    def _continue(self, chunk: Chunk) -> None:
        rows = list(chunk.rows)
        ref = self._reference
        if (
            ref is not None
            and self._options.header.repeated
            and not chunk.headerless
            and self._same_repeat(rows[0].cells, ref)
        ):
            rows = rows[1:]
        self._parts.append((chunk.page, rows))

    def _same_repeat(self, cells: Sequence[str], ref: Sequence[str]) -> bool:
        if self._labels is not None:
            return self._same(cells, ref)
        return len(cells) == len(ref) and all(
            _collapse_ws(a) == _collapse_ws(b) for a, b in zip(cells, ref, strict=True)
        )

    def close(self) -> None:
        """Finish the open table, if any, and add it to the blocks."""
        if not self._open:
            return
        pages = [rows for _, rows in self._parts]
        mode = _stitch.resolve_mode(
            self._options.stitch.mode,
            pages,
            self._explicit_anchor or self._grid == "text",
            self._anchor,
        )
        merged = _stitch.stitch(
            pages,
            mode,
            self._options.stitch.carry_across_empty_pages,
            self._anchor,
            self._options.line_join,
        )
        traces = tuple(
            RowTrace(r.page, r.y0, r.y1, r.fill, r.continued_from, r.lines)
            for r in merged
        )
        numbers = tuple(sorted({page for page, _ in self._parts}))
        self.blocks.append(
            Table(self._names, tuple(r.cells for r in merged), traces, numbers)
        )
        self._open = False
        self._parts = []
        self._reference = None

    def _emit(self, paragraphs: Sequence[Paragraph]) -> None:
        if self._options.include_text:
            self.blocks.extend(paragraphs)

    def add_page(self, items: Sequence[Paragraph | Chunk], titles: int = 0) -> None:
        """Feed one page's items in order.

        The first ``titles`` items are paragraphs drawn by a title band. They
        never end an open table, and they are dropped when the table goes on.
        """
        if not items:
            self.close()
            return
        held: list[Paragraph] = []
        for position, item in enumerate(items):
            if isinstance(item, Paragraph):
                if position < titles and self._open:
                    held.append(item)
                    continue
                self.close()
                self._emit(held)
                held = []
                self._emit([item])
            elif (
                position == len(held)
                and self._open
                and len(item.spans) == self._width
                and item.grid == self._grid
            ):
                held = []
                self._continue(item)
            else:
                self.close()
                self._emit(held)
                held = []
                self._start(item)
        self._emit(held)


def _context(page: Page, options: ReadOptions, use_cells: bool) -> _footer.PageContext:
    if not use_cells:
        return _footer.PageContext(None, ())
    bands = group_rect_bands(page.rects, options.tolerances.band_ndigits)
    if not bands:
        return _footer.PageContext(None, ())
    first = leading_title_count([len(b.rects) for b in bands], options.skip_title_band)
    origins = tuple(r.x0 for r in bands[first].rects)
    spans = tuple((b.y0, b.y1) for b in bands if len(b.rects) >= 2)
    return _footer.PageContext(min(b.y0 for b in bands), origins, spans)


def _check_pages(pages: Sequence[int] | None) -> None:
    if pages is None:
        return
    for number in pages:
        if isinstance(number, bool) or not isinstance(number, int) or number < 0:
            raise ValueError(f"pages must be zero-based page numbers, got {number!r}")


def read_pdf(
    source: Source,
    options: ReadOptions | None = None,
    *,
    pages: Iterable[int] | None = None,
    password: str = "",
) -> Document:
    """Read a text-based PDF into paragraphs and tables, in reading order.

    ``source`` is a path, the bytes of a PDF, or a binary file object.
    ``pages`` is an iterable of zero-based page numbers (default: all).
    Raises ``PdfReadError`` when the file cannot be read.
    """
    opts = options if options is not None else ReadOptions()
    chosen = None if pages is None else tuple(pages)
    _check_pages(chosen)
    loaded, count = load_pages(source, chosen, password, opts.undefined_glyph)
    flags = [
        opts.grid == "cells"
        or (
            opts.grid == "auto"
            and bool(group_rect_bands(p.rects, opts.tolerances.band_ndigits))
        )
        for p in loaded
    ]
    contexts = [_context(p, opts, use) for p, use in zip(loaded, flags, strict=True)]
    footers = _footer.detect(
        loaded,
        contexts,
        opts.footer,
        opts.tolerances.edge_slack_pt,
        opts.tolerances.centred_tol_pt,
    )
    assembler = _Assembler(opts)
    carry: _text_grid.Spans | None = None
    for page, use, footer in zip(loaded, flags, footers, strict=True):
        lines = _footer.strip_footer_glyphs(
            page.lines, footer, opts.footer.strip_glyphs
        )
        if use:
            bands = group_rect_bands(page.rects, opts.tolerances.band_ndigits)
            items, titles = _cells.page_items(page, bands, lines, opts)
            carry = None
        else:
            items, carry = _text_grid.page_items(page, lines, opts, carry)
            titles = 0
            if not items:
                carry = None
        assembler.add_page(items, titles)
    assembler.close()
    return Document(tuple(assembler.blocks), count)


def read_table(
    source: Source,
    options: ReadOptions | None = None,
    *,
    pages: Iterable[int] | None = None,
    password: str = "",
) -> Table:
    """Read a PDF that holds exactly one table and return it.

    Raises ``TableCountError`` when the PDF holds no table or more than one.
    """
    found = read_pdf(source, options, pages=pages, password=password).tables
    if len(found) != 1:
        raise TableCountError(f"expected exactly one table, found {len(found)}")
    return found[0]
