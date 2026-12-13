"""A title band repeated on each page does not end a table that runs on."""

from pdfsense import read_pdf, read_table

ONE_WIDE = [72.0, 432.0]
TWO_COLS = [72.0, 252.0, 432.0]
HEADER = ["Fruit", "Qty"]


def _titled_page(draw_table, rows):
    def page(p):
        draw_table(p, 720, [["Fruit inventory"]], ONE_WIDE)
        draw_table(p, 690, [HEADER, *rows], TWO_COLS)

    return page


def test_title_band_on_every_page_keeps_one_table(make_pdf, draw_table):
    pages = [
        _titled_page(draw_table, [["Apple", "3"], ["Pear", "12"]]),
        _titled_page(draw_table, [["Plum", "5"], ["Fig", "7"]]),
        _titled_page(draw_table, [["Lime", "9"]]),
    ]
    table = read_table(make_pdf(*pages))
    assert table.columns == tuple(HEADER)
    assert [r[0] for r in table.rows] == ["Apple", "Pear", "Plum", "Fig", "Lime"]
    assert table.pages == (0, 1, 2)


def test_different_paragraph_between_tables_ends_the_first(make_pdf, draw_table):
    def first(p):
        draw_table(p, 690, [HEADER, ["Apple", "3"]], TWO_COLS)

    def second(p):
        p.text(72, 740, "A new section starts here")
        draw_table(p, 690, [HEADER, ["Plum", "5"]], TWO_COLS)

    doc = read_pdf(make_pdf(first, second))
    assert len(doc.tables) == 2
    assert doc.tables[0].rows == (("Apple", "3"),)
    assert doc.tables[1].rows == (("Plum", "5"),)
