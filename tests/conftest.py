"""Shared fixtures: in-memory PDF builders for the test modules."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from _pdfgen import Doc, PageDraw, text_width

EDGES = [72.0, 192.0, 312.0, 432.0]
GREY = (0.9, 0.9, 0.9)
WHITE = (1.0, 1.0, 1.0)

type DrawPage = Callable[[PageDraw], None]
type Cells = list[str | list[str]]


@pytest.fixture
def make_pdf() -> Callable[..., bytes]:
    """Return ``build(*page_draw_callables)``: one callable per page, PDF bytes out."""

    def build(*draws: DrawPage, width: float = 612, height: float = 792) -> bytes:
        doc = Doc(width, height)
        for draw in draws:
            draw(doc.page())
        return doc.to_bytes()

    return build


@pytest.fixture
def draw_table() -> Callable[..., float]:
    """Return ``draw(page, y_top, rows, edges=EDGES, alternate=False)`` -> bottom y.

    Each row is a list of cells; a cell is a string or a list of lines.
    """

    def draw(
        page: PageDraw,
        y_top: float,
        rows: list[Cells],
        edges: list[float] | None = None,
        alternate: bool = False,
    ) -> float:
        y = y_top
        for number, cells in enumerate(rows):
            fill = GREY if alternate and number % 2 == 0 else WHITE
            y = page.grid_row(y, edges or EDGES, cells, fill)
        return y

    return draw


@pytest.fixture
def table_page(draw_table: Callable[..., float]) -> Callable[..., DrawPage]:
    """Return ``make(rows, y_top=650, alternate=False, edges=None)`` -> page callable."""

    def make(
        rows: list[Cells],
        y_top: float = 650,
        alternate: bool = False,
        edges: list[float] | None = None,
    ) -> DrawPage:
        def draw(page: PageDraw) -> None:
            draw_table(page, y_top, rows, edges, alternate)

        return draw

    return make


@pytest.fixture
def text_rows() -> Callable[..., float]:
    """Return ``draw(page, y, rows, xs=(72, 200, 330), pitch=12)`` -> last baseline.

    Each row is a sequence of strings, one per column start in ``xs``; an empty
    string draws nothing. Rows go downwards from baseline ``y``.
    """

    def draw(
        page: PageDraw,
        y: float,
        rows: list[tuple[str, ...]],
        xs: tuple[float, ...] = (72, 200, 330),
        pitch: float = 12,
    ) -> float:
        for number, row in enumerate(rows):
            for x, cell in zip(xs, row, strict=False):
                if cell:
                    page.text(x, y - pitch * number, cell)
        return y - pitch * (len(rows) - 1)

    return draw


@pytest.fixture
def width_of() -> Callable[[str], float]:
    """Return the Helvetica width in points of a string at size 10."""
    return text_width


@pytest.fixture
def fruit_pdf(
    make_pdf: Callable[..., bytes], draw_table: Callable[..., float]
) -> bytes:
    """A one-page PDF: a heading, a three-row Fruit/Qty/Price table, a closing line."""

    def page(p: PageDraw) -> None:
        p.text(72, 700, "Fruit list")
        bottom = draw_table(
            p,
            650,
            [["Fruit", "Qty", "Price"], ["Apple", "3", "1.50"], ["Pear", "12", "2.25"]],
        )
        p.text(72, bottom - 40, "End of list")

    return make_pdf(page)
