"""Exception types raised by pdfsense."""

from __future__ import annotations


class PdfReadError(ValueError):
    """The source could not be read as a PDF, or its content broke a rule."""


class HeaderMismatchError(PdfReadError):
    """The first row of a table does not match the expected header labels."""


class ColumnMismatchError(PdfReadError):
    """The number of columns found differs from the number expected."""


class TableCountError(PdfReadError):
    """``read_table`` found zero tables or more than one."""
