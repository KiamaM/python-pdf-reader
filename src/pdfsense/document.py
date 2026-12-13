"""Public result types: tables, paragraphs and the document that holds them."""

from __future__ import annotations

from dataclasses import dataclass

from . import _render


@dataclass(frozen=True)
class RowTrace:
    """Where a row came from: page, vertical extent, fill and source lines."""

    page: int
    y0: float
    y1: float
    fill: tuple[float, ...] | None
    continued_from_page: int | None
    lines: tuple[str, ...]


@dataclass(frozen=True)
class Paragraph:
    """A block of running text on one page (zero-based page index)."""

    page: int
    text: str


@dataclass(frozen=True)
class Table:
    """A table: column names, rows of cell text, one trace per row, its pages."""

    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    traces: tuple[RowTrace, ...]
    pages: tuple[int, ...]

    def to_records(self) -> list[dict[str, str]]:
        """Return one dict per row keyed by column name."""
        return _render.records(self.columns, self.rows)

    def to_text(self) -> str:
        """Return the table as plain text, cells joined by ``" | "``."""
        return _render.table_text(self.columns, self.rows)

    def to_markdown(self) -> str:
        """Return the table as a GitHub-style Markdown table."""
        return _render.table_markdown(self.columns, self.rows)


@dataclass(frozen=True)
class Document:
    """Everything read from a PDF: paragraphs and tables in reading order."""

    blocks: tuple[Paragraph | Table, ...]
    page_count: int

    @property
    def tables(self) -> tuple[Table, ...]:
        """The tables in the document, in reading order."""
        return tuple(b for b in self.blocks if isinstance(b, Table))

    def _join(self, table_fn: str) -> str:
        parts: list[str] = []
        for block in self.blocks:
            if isinstance(block, Paragraph):
                parts.append(block.text)
            else:
                parts.append(getattr(block, table_fn)())
        return _render.join_blocks(parts)

    def to_text(self) -> str:
        """Return the document as plain text."""
        return self._join("to_text")

    def to_markdown(self) -> str:
        """Return the document as Markdown."""
        return self._join("to_markdown")

    def to_records(self) -> list[list[dict[str, str]]]:
        """Return the records of each table, one list per table."""
        return [t.to_records() for t in self.tables]
