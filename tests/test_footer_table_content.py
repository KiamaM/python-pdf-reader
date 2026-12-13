"""Footer rules never take table content, and a footer sharing a row's baseline goes alone."""

from pdfsense import Paragraph, read_pdf, read_table

HEADER = ["Fruit", "Qty", "Price"]
LAST = ["Zeta Unit 7", "9", "4.00"]
EDGES = [72.0, 192.0, 312.0, 432.0]
GREY = (0.8, 0.8, 0.8)
WHITE = (1.0, 1.0, 1.0)
HEIGHT = 18.0


def _band(p, top, cells, size=10.0, fill=WHITE):
    """Draw one table row whose top edge is ``top``; its text baseline is top - 13."""
    for index, cell in enumerate(cells):
        p.rect(EDGES[index], top - HEIGHT, EDGES[index + 1], top, fill)
        p.text(EDGES[index] + 4, top - 13, cell, size)


def _fixed_height_page(p, number, footer=None):
    """A header in the top zone and a constant last row in the bottom zone."""
    _band(p, 780, HEADER)
    _band(p, 700, [f"Plum {number}", str(number), "1.50"])
    _band(p, 60, LAST)
    if footer is not None:
        footer(p, number)


def _rows(pages):
    out = []
    for number in range(1, pages + 1):
        out += [(f"Plum {number}", str(number), "1.50"), tuple(LAST)]
    return tuple(out)


def _build(make_pdf, pages, footer=None):
    return make_pdf(
        *[lambda p, n=n: _fixed_height_page(p, n, footer) for n in range(1, pages + 1)]
    )


def test_fixed_height_header_and_last_row_are_kept(make_pdf):
    table = read_table(_build(make_pdf, 4))
    assert table.columns == tuple(HEADER)
    assert table.rows == _rows(4)


def test_footer_overprinted_on_the_last_row_goes_and_the_row_stays(make_pdf):
    def footer(p, number):
        p.text(200, 47, f"Snapshot taken 03/04/2031 1{number}:4{number}", 8)

    table = read_table(_build(make_pdf, 4, footer))
    assert table.rows == _rows(4)


def test_footer_whose_words_vary_goes_whole(make_pdf):
    words = ["alpha", "beta", "gamma", "delta"]

    def footer(p, number):
        p.text(72, 25, f"Ref {words[number - 1]}", 8)
        p.text(400, 25, "Printed by Q", 8)

    doc = read_pdf(_build(make_pdf, 4, footer))
    assert [b for b in doc.blocks if isinstance(b, Paragraph)] == []
    assert doc.tables[0].rows == _rows(4)


def test_footer_on_the_last_rows_baseline_leaves_both_pages_rows_apart(make_pdf):
    names = ["Fig", "Lime", "Kiwi", "Plum", "Date", "Mango", "Pear", "Apple"]

    def row(p, index, top):
        cells = HEADER if index == 0 else [names[index - 1], str(index), f"{index}.25"]
        _band(p, top, cells, 9.0, GREY if index % 2 == 0 else WHITE)

    def first(p):
        for index in range(6):
            row(p, index, 60 + HEIGHT * (5 - index))
        p.text(240, 47, "Listing page 1", 8)

    def second(p):
        for index in range(6, 9):
            row(p, index, 60 + HEIGHT * (8 - index))
        p.text(240, 47, "Listing page 2", 8)

    table = read_table(make_pdf(first, second))
    expected = tuple((names[i - 1], str(i), f"{i}.25") for i in range(1, 9))
    assert table.rows == expected
