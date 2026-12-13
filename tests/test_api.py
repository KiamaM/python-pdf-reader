"""Inputs, validation and errors of the public functions."""

from io import BytesIO
from pathlib import Path

import pytest

import pdfsense
from pdfsense import (
    Column,
    FooterSpec,
    PdfReadError,
    ReadOptions,
    read_pdf,
    read_table,
)


def test_path_bytes_and_file_inputs_equal(fruit_pdf, tmp_path):
    path = tmp_path / "fruit.pdf"
    path.write_bytes(fruit_pdf)
    expected = read_pdf(fruit_pdf)
    with path.open("rb") as handle:
        from_handle = read_pdf(handle)
    assert read_pdf(str(path)) == expected
    assert read_pdf(Path(path)) == expected
    assert read_pdf(BytesIO(fruit_pdf)) == expected
    assert from_handle == expected


def test_invalid_bytes_raise_pdf_read_error():
    try:
        read_pdf(b"not a pdf")
    except PdfReadError as error:
        cause = error.__cause__
    else:
        raise AssertionError("no PdfReadError")
    assert cause is not None


def test_pdf_read_error_is_a_value_error():
    assert issubclass(PdfReadError, ValueError)


def test_pages_selects_a_page(make_pdf, table_page):
    header = ["Fruit", "Qty", "Price"]
    pdf = make_pdf(
        table_page([header, ["Apple", "3", "1.50"]]),
        table_page([header, ["Pear", "12", "2.25"]]),
    )
    doc = read_pdf(pdf, pages=[1])
    assert doc.page_count == 1
    assert doc.tables[0].pages == (1,)


def test_bad_pages_raise_value_error(fruit_pdf):
    for pages in ([-1], [True], ["a"]):
        with pytest.raises(ValueError):
            read_pdf(fruit_pdf, pages=pages)


def test_bad_source_type_raises_type_error():
    with pytest.raises(TypeError):
        read_pdf(123)


def test_option_validation_raises_value_error():
    builds = [
        lambda: ReadOptions(grid="bad"),
        lambda: ReadOptions(columns=[]),
        lambda: ReadOptions(columns=["A", "A"]),
        lambda: ReadOptions(
            columns=[Column("A", anchor=True), Column("B", anchor=True)]
        ),
        lambda: ReadOptions(undefined_glyph="{bad}"),
        lambda: Column("A", x0=1),
        lambda: Column("A", x0=5, x1=2),
        lambda: FooterSpec(min_pages=0),
    ]
    for build in builds:
        with pytest.raises(ValueError):
            build()


def test_image_only_page_has_no_blocks(make_pdf):
    def page(p):
        p.rect(100, 100, 300, 300)

    assert read_pdf(make_pdf(page)).blocks == ()


def test_py_typed_ships_with_the_package():
    assert (Path(pdfsense.__file__).parent / "py.typed").is_file()


def test_read_table_accepts_options(fruit_pdf):
    table = read_table(fruit_pdf, ReadOptions(columns=["Fruit", "Qty", "Price"]))
    assert table.rows[0] == ("Apple", "3", "1.50")
