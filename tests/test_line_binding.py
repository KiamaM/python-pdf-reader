"""A text line belongs to a row only when its centre is inside the row."""

from pdfsense import Paragraph, read_pdf, read_table

HEADER = ["Item", "Code", "Qty"]
ROW = ["Widget A", "X-1001", "12"]


def test_line_centred_below_the_last_row_is_not_bound_to_it(make_pdf, draw_table):
    def page(p):
        bottom = draw_table(p, 650, [HEADER, ROW])
        p.text(76, bottom - 6, "Note: values shown")

    pdf = make_pdf(page)
    assert read_table(pdf).rows == (tuple(ROW),)
    assert read_pdf(pdf).blocks[-1] == Paragraph(0, "Note: values shown")
