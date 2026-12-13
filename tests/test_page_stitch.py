"""Rows split across pages are merged back into one row."""

from pdfsense import ReadOptions, StitchSpec, read_pdf, read_table
from pdfsense._model import Row
from pdfsense._stitch import stitch

HEADER = ["Fruit", "Qty", "Price"]
GREY_FILL = (0.9, 0.9, 0.9)


def test_fill_row_split_across_pages(make_pdf, table_page):
    first = table_page(
        [HEADER, ["Apple", "3", "1.50"], ["Pear", "12", ""]], alternate=True
    )
    second = table_page([["", "", "2.25"], ["Plum", "4", "0.80"]], alternate=True)
    table = read_table(make_pdf(first, second))
    assert table.rows == (
        ("Apple", "3", "1.50"),
        ("Pear", "12", "2.25"),
        ("Plum", "4", "0.80"),
    )
    merged = table.traces[1]
    assert merged.continued_from_page == 0
    assert merged.page == 1


def test_a_continuation_only_page_carries_the_tail(make_pdf, table_page):
    first = table_page(
        [HEADER, ["Apple", "3", "1.50"], ["Pear", "", ""]], alternate=True
    )
    second = table_page([["", "12", ""]], alternate=True)
    third = table_page([["", "", "2.25"]], alternate=True)
    pdf = make_pdf(first, second, third)
    assert read_table(pdf).rows[-1] == ("Pear", "12", "2.25")
    options = ReadOptions(stitch=StitchSpec(carry_across_empty_pages=False))
    assert read_table(pdf, options).rows[-1] == ("", "", "2.25")


def test_stitch_does_not_merge_across_a_none_page():
    def row(page, cells):
        return Row(page, 700.0, 680.0, GREY_FILL, cells, ((),) * len(cells))

    tail = row(0, ("a", "b"))
    head = row(2, ("", "c"))
    pages = [[tail], None, [head]]
    merged = stitch(pages, "fill", True, 0, " ")
    assert [r.cells for page in merged if page for r in page] == [("a", "b"), ("", "c")]


def test_a_text_only_page_splits_the_table_in_two(make_pdf, table_page):
    def words(p):
        p.text(72, 600, "Only words here")

    first = table_page([HEADER, ["Apple", "3", "1.50"]])
    last = table_page([HEADER, ["Pear", "12", "2.25"]])
    doc = read_pdf(make_pdf(first, words, last))
    assert len(doc.tables) == 2


def test_fill_mode_merges_when_every_row_has_the_same_fill(make_pdf, table_page):
    first = table_page([HEADER, ["Apple", "3", "1.50"], ["Pear", "12", "2.25"]])
    second = table_page([["Plum", "4", "0.80"]])
    pdf = make_pdf(first, second)
    assert len(read_table(pdf).rows) == 3
    options = ReadOptions(stitch=StitchSpec(mode="fill"))
    assert read_table(pdf, options).rows[-1] == ("Pear Plum", "12 4", "2.25 0.80")
