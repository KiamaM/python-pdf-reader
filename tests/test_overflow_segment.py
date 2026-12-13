"""Text that overflows its cell stays in the column it started in."""

from itertools import pairwise

from pdfsense import read_table

NARROW = [72.0, 100.0, 200.0, 300.0]
ABUTTING = [72.0, 150.0, 300.0, 432.0]


def _data_row(page, edges, y_top):
    for left, right in pairwise(edges):
        page.rect(left, y_top - 18, right, y_top)
    return y_top - 18


def test_one_string_overflowing_a_narrow_cell_stays_in_its_column(make_pdf, draw_table):
    def page(p):
        bottom = draw_table(p, 700, [["Code", "Name", "Note"]], NARROW)
        _data_row(p, NARROW, bottom)
        p.text(76, bottom - 13, "12345678")
        p.text(304, bottom - 13, "ok")

    table = read_table(make_pdf(page))
    assert table.rows == (("12345678", "", "ok"),)


def test_two_strings_in_abutting_cells_stay_apart(make_pdf, draw_table):
    def page(p):
        bottom = draw_table(p, 700, [["Left", "Right", "Note"]], ABUTTING)
        _data_row(p, ABUTTING, bottom)
        p.text(125, bottom - 13, "Alpha")
        p.text(150.5, bottom - 13, "Beta")

    table = read_table(make_pdf(page))
    assert table.rows == (("Alpha", "Beta", ""),)


EVEN = [72.0, 192.0, 312.0, 432.0]


def test_overflowing_cell_interleaved_with_its_neighbour_keeps_its_letters(
    make_pdf, draw_table, width_of
):
    word = "Kiwi"

    def page(p):
        bottom = draw_table(p, 700, [["Name", "Note", "Code"]], EVEN)
        _data_row(p, EVEN, bottom)
        p.text(195 - width_of(word), bottom - 13, word)
        p.text(190, bottom - 13, "Zed")

    table = read_table(make_pdf(page))
    assert table.rows == ((word, "Zed", ""),)


def test_cells_that_do_not_overlap_are_unchanged(make_pdf, draw_table):
    def page(p):
        bottom = draw_table(p, 700, [["Name", "Note", "Code"]], EVEN)
        _data_row(p, EVEN, bottom)
        p.text(76, bottom - 13, "Kiwi")
        p.text(200, bottom - 13, "Zed")
        p.text(320, bottom - 13, "Q1")

    table = read_table(make_pdf(page))
    assert table.rows == (("Kiwi", "Zed", "Q1"),)
