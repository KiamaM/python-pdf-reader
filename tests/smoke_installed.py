"""Check an installed pdfsense: run it directly with the interpreter under test."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE_DIR = (HERE.parent / "src").resolve()

sys.path.insert(0, str(HERE))

from _pdfgen import Doc

import pdfsense


def main() -> None:
    package_file = Path(pdfsense.__file__).resolve()
    assert SOURCE_DIR not in package_file.parents, "pdfsense was imported from src"

    doc = Doc()
    page = doc.page()
    edges = [72.0, 192.0, 312.0]
    bottom = page.grid_row(650, edges, ["Fruit", "Qty"], (1.0, 1.0, 1.0))
    page.grid_row(bottom, edges, ["Apple", "3"], (1.0, 1.0, 1.0))

    markdown = pdfsense.read_pdf(doc.to_bytes()).to_markdown()
    assert markdown == "| Fruit | Qty |\n|---|---|\n| Apple | 3 |", markdown
    print("smoke ok", pdfsense.__version__)


main()
