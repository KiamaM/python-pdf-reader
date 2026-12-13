"""Header rows: matching, mismatches and repeats on later pages."""

import pytest

from pdfsense import (
    ColumnMismatchError,
    HeaderMismatchError,
    HeaderSpec,
    ReadOptions,
    read_table,
)

LABELS = ["Fruit", "Qty", "Price"]
HEADER = ["Fruit", "Qty", "Price"]
APPLE = ["Apple", "3", "1.50"]
PEAR = ["Pear", "12", "2.25"]


def test_matching_labels_pass_and_page_two_repeat_is_dropped(make_pdf, table_page):
    pdf = make_pdf(table_page([HEADER, APPLE]), table_page([HEADER, PEAR]))
    table = read_table(pdf, ReadOptions(columns=LABELS))
    assert table.columns == tuple(LABELS)
    assert table.rows == (tuple(APPLE), tuple(PEAR))
    assert table.pages == (0, 1)


def test_inferred_header_repeat_dropped(make_pdf, table_page):
    pdf = make_pdf(table_page([HEADER, APPLE]), table_page([HEADER, PEAR]))
    table = read_table(pdf)
    assert table.columns == ("Fruit", "Qty", "Price")
    assert table.rows == (tuple(APPLE), tuple(PEAR))
    assert table.pages == (0, 1)


def test_repeated_off_keeps_the_page_two_header_row(make_pdf, table_page):
    pdf = make_pdf(table_page([HEADER, APPLE]), table_page([HEADER, PEAR]))
    table = read_table(pdf, ReadOptions(header=HeaderSpec(repeated=False)))
    assert table.rows == (tuple(APPLE), tuple(HEADER), tuple(PEAR))


def test_mismatch_raises_naming_both_rows(make_pdf, table_page):
    pdf = make_pdf(table_page([["Fruit", "Count", "Price"], APPLE]))
    try:
        read_table(pdf, ReadOptions(columns=LABELS))
    except HeaderMismatchError as error:
        message = str(error)
    else:
        raise AssertionError("no HeaderMismatchError")
    assert "Count" in message
    assert "Qty" in message


def test_rect_count_mismatch_raises_column_error(make_pdf, table_page):
    pdf = make_pdf(table_page([HEADER, APPLE]))
    with pytest.raises(ColumnMismatchError):
        read_table(pdf, ReadOptions(columns=["Fruit", "Qty"]))


def test_data_row_sharing_one_label_value_survives(make_pdf, table_page):
    shares = ["Fruit", "9", "4.00"]
    pdf = make_pdf(table_page([HEADER, APPLE]), table_page([HEADER, shares]))
    table = read_table(pdf, ReadOptions(columns=LABELS))
    assert table.rows == (tuple(APPLE), tuple(shares))


def test_majority_is_opt_in(make_pdf, table_page):
    pdf = make_pdf(table_page([["Fruit", "Qty", "Cost"], APPLE]))
    with pytest.raises(HeaderMismatchError):
        read_table(pdf, ReadOptions(columns=LABELS))
    options = ReadOptions(columns=LABELS, header=HeaderSpec(match="majority"))
    assert read_table(pdf, options).rows == (tuple(APPLE),)


def test_match_none_keeps_every_row(make_pdf, table_page):
    pdf = make_pdf(table_page([HEADER, APPLE]))
    options = ReadOptions(columns=LABELS, header=HeaderSpec(match="none"))
    table = read_table(pdf, options)
    assert table.columns == tuple(LABELS)
    assert table.rows == (tuple(HEADER), tuple(APPLE))
