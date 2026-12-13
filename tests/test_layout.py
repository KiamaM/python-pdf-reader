"""The reader leaves pdfminer untouched and is safe across threads."""

from concurrent.futures import ThreadPoolExecutor

import pdfminer.converter
import pdfminer.layout
import pdfminer.pdfdevice
from pdfminer.pdfinterp import PDFResourceManager

from pdfsense import read_pdf
from pdfsense._layout import _SegmentAggregator

MODULES = (pdfminer.converter, pdfminer.layout, pdfminer.pdfdevice)


def test_undefined_glyph_uses_the_format():
    default = _SegmentAggregator(PDFResourceManager(), "(cid:{cid})")
    assert default.handle_undefined_char(object(), 7) == "(cid:7)"
    custom = _SegmentAggregator(PDFResourceManager(), "<{cid}>")
    assert custom.handle_undefined_char(object(), 7) == "<7>"


def test_pdfminer_modules_are_unchanged_after_a_read(fruit_pdf):
    before = [dict(vars(m)) for m in MODULES]
    read_pdf(fruit_pdf)
    assert [dict(vars(m)) for m in MODULES] == before


def test_threads_give_the_serial_result(fruit_pdf):
    serial = read_pdf(fruit_pdf)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(read_pdf, [fruit_pdf] * 8))
    assert all(result == serial for result in results)
