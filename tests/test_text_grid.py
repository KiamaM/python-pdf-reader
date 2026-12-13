"""Tables without ruling lines are found from the text positions alone."""

from pdfsense import Column, Paragraph, ReadOptions, Table, read_pdf, read_table

TABLE = [
    ("Item", "Code", "Qty"),
    ("Widget A", "X-1001", "12"),
    ("Widget B", "X-1002", "7"),
    ("Gadget C", "X-1003", "30"),
]
BODY = (
    ("Widget A", "X-1001", "12"),
    ("Widget B", "X-1002", "7"),
    ("Gadget C", "X-1003", "30"),
)


def _one_table_page(text_rows):
    def page(p):
        text_rows(p, 700, TABLE)

    return page


def test_gutter_columns_no_options(make_pdf, text_rows):
    table = read_table(make_pdf(_one_table_page(text_rows)))
    assert table.columns == ("Item", "Code", "Qty")
    assert table.rows == BODY


def test_explicit_bounds_override(make_pdf, text_rows):
    columns = [
        Column("Item", 72, 180),
        Column("Code", 180, 300),
        Column("Qty", 300, 432),
    ]
    table = read_table(
        make_pdf(_one_table_page(text_rows)), ReadOptions(columns=columns)
    )
    assert table.columns == ("Item", "Code", "Qty")
    assert table.rows == BODY


def test_header_label_positions_set_the_columns(make_pdf, text_rows):
    options = ReadOptions(columns=["Item", "Code", "Qty"])
    table = read_table(make_pdf(_one_table_page(text_rows)), options)
    assert table.rows == BODY


def test_unruled_table_found(make_pdf, text_rows):
    def page(p):
        p.text(72, 720, "Parts list")
        text_rows(p, 684, TABLE)

    doc = read_pdf(make_pdf(page))
    assert doc.blocks[0] == Paragraph(0, "Parts list")
    assert isinstance(doc.blocks[1], Table)
    assert doc.blocks[1].rows == BODY


def test_prose_is_not_a_table(make_pdf):
    def page(p):
        p.text(72, 700, "ox")
        p.text(150, 700, "it")
        p.text(72, 688, "stone path stone path")
        p.text(200, 688, "gate")
        p.text(72, 676, "stone path stone path stone path")
        p.text(300, 676, "end")

    doc = read_pdf(make_pdf(page))
    assert doc.tables == ()
    assert all(isinstance(b, Paragraph) for b in doc.blocks)


def test_anchor_records_rejoin_wrapped_rows(make_pdf, text_rows):
    rows = [
        ("Item", "Code", "Note"),
        ("Widget A", "X-1001", "first line"),
        ("", "", "second line"),
        ("Widget B", "X-1002", "other"),
    ]

    def page(p):
        text_rows(p, 700, rows)

    options = ReadOptions(columns=[Column("Item", anchor=True), "Code", "Note"])
    table = read_table(make_pdf(page), options)
    assert table.rows == (
        ("Widget A", "X-1001", "first line second line"),
        ("Widget B", "X-1002", "other"),
    )


def test_anchor_row_continues_on_next_page(make_pdf, text_rows):
    def first(p):
        text_rows(
            p,
            700,
            [
                ("Item", "Code", "Note"),
                ("Widget A", "X-1001", "alpha"),
                ("Widget B", "X-1002", "first part"),
            ],
        )

    def second(p):
        text_rows(
            p,
            700,
            [
                ("", "", "second part"),
                ("Widget C", "X-1003", "tail"),
                ("Widget D", "X-1004", "last"),
            ],
        )

    table = read_table(make_pdf(first, second))
    assert len(table.rows) == 4
    assert table.rows[1] == ("Widget B", "X-1002", "first part second part")
