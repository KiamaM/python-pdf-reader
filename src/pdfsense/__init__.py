"""pdfsense: read text-based PDFs as paragraphs and tables."""

from importlib.metadata import PackageNotFoundError, version

from ._layout import Source
from .api import read_pdf, read_table
from .document import Document, Paragraph, RowTrace, Table
from .errors import (
    ColumnMismatchError,
    HeaderMismatchError,
    PdfReadError,
    TableCountError,
)
from .options import (
    Column,
    FooterSpec,
    HeaderSpec,
    ReadOptions,
    StitchSpec,
    Tolerances,
)

try:
    __version__ = version("pdfsense")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = [
    "Column",
    "ColumnMismatchError",
    "Document",
    "FooterSpec",
    "HeaderMismatchError",
    "HeaderSpec",
    "Paragraph",
    "PdfReadError",
    "ReadOptions",
    "RowTrace",
    "Source",
    "StitchSpec",
    "Table",
    "TableCountError",
    "Tolerances",
    "__version__",
    "read_pdf",
    "read_table",
]
