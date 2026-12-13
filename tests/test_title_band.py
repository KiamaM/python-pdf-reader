"""A one-rectangle band above the table is a title, not a row."""

import pytest

from pdfsense import ColumnMismatchError, Paragraph, ReadOptions, read_pdf, read_table

ONE_WIDE = [72.0, 432.0]


def _titled(draw_table):
    def page(p):
        draw_table(p, 700, [["Fruit inventory"]], ONE_WIDE)
        draw_table(p, 670, [["Fruit", "Qty", "Price"], ["Apple", "3", "1.50"]])

    return page


def test_one_rect_title_band_is_skipped(make_pdf, draw_table):
    doc = read_pdf(make_pdf(_titled(draw_table)))
    assert doc.blocks[0] == Paragraph(0, "Fruit inventory")
    assert doc.tables[0].columns == ("Fruit", "Qty", "Price")
    assert doc.tables[0].rows == (("Apple", "3", "1.50"),)


def test_title_band_kept_when_skipping_is_off(make_pdf, draw_table):
    options = ReadOptions(skip_title_band=False)
    with pytest.raises(ColumnMismatchError):
        read_pdf(make_pdf(_titled(draw_table)), options)


def test_one_column_table_keeps_every_data_band(make_pdf, draw_table):
    def page(p):
        draw_table(p, 650, [["Item"], ["One"], ["Two"]], ONE_WIDE)

    table = read_table(make_pdf(page))
    assert table.columns == ("Item",)
    assert table.rows == (("One",), ("Two",))
