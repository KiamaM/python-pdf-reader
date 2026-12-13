"""A cell that wraps onto several lines is read as one value."""

from pdfsense import ReadOptions, read_table
from pdfsense._columns import join_fragments

HEADER = ["Item", "Note", "Owner"]
WRAPPED = ["Widget A", ["one two", "three four", "five six"], "Sam"]


def test_three_line_cell_joined(make_pdf, table_page):
    table = read_table(make_pdf(table_page([HEADER, WRAPPED])))
    assert table.rows == (("Widget A", "one two three four five six", "Sam"),)


def test_line_join_option_sets_the_separator(make_pdf, table_page):
    pdf = make_pdf(table_page([HEADER, WRAPPED]))
    table = read_table(pdf, ReadOptions(line_join="\n"))
    assert table.rows[0][1] == "one two\nthree four\nfive six"


def test_join_fragments_orders_lines_then_left_to_right():
    fragments = [(1, 10.0, "c"), (0, 50.0, "b"), (0, 5.0, "a")]
    assert join_fragments(fragments, " ") == "a b c"
    assert join_fragments(fragments, "") == "abc"
