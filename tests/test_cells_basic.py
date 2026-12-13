"""Tables drawn as filled cells: columns come from the rectangles."""

from pdfsense import ReadOptions, read_pdf, read_table

FRUIT_ROWS = (("Apple", "3", "1.50"), ("Pear", "12", "2.25"))


def test_inferred_columns_no_options(fruit_pdf):
    table = read_table(fruit_pdf)
    assert table.columns == ("Fruit", "Qty", "Price")
    assert table.rows == FRUIT_ROWS
    assert table.pages == (0,)


def test_explicit_columns_match_inferred(fruit_pdf):
    inferred = read_table(fruit_pdf)
    explicit = read_table(fruit_pdf, ReadOptions(columns=["Fruit", "Qty", "Price"]))
    assert explicit.columns == inferred.columns
    assert explicit.rows == inferred.rows


def test_grid_cells_forces_the_rectangle_reader(fruit_pdf):
    table = read_table(fruit_pdf, ReadOptions(grid="cells"))
    assert table.rows == FRUIT_ROWS


def test_to_records_reads_values_by_column(fruit_pdf):
    records = read_pdf(fruit_pdf).to_records()
    assert records == [
        [
            {"Fruit": "Apple", "Qty": "3", "Price": "1.50"},
            {"Fruit": "Pear", "Qty": "12", "Price": "2.25"},
        ]
    ]
