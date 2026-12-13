"""Plain text, Markdown and record renderers."""

from __future__ import annotations

from collections.abc import Sequence


def record_keys(columns: Sequence[str]) -> list[str]:
    """Return unique dict keys: duplicates get ``_2``, empty names ``column_<i>``."""
    keys: list[str] = []
    used: set[str] = set()
    for index, name in enumerate(columns):
        base = name or f"column_{index}"
        key = base
        count = 1
        while key in used:
            count += 1
            key = f"{base}_{count}"
        used.add(key)
        keys.append(key)
    return keys


def records(
    columns: Sequence[str], rows: Sequence[Sequence[str]]
) -> list[dict[str, str]]:
    """Return one dict per row keyed by column name."""
    keys = record_keys(columns)
    return [dict(zip(keys, row, strict=False)) for row in rows]


def _text_cell(cell: str) -> str:
    return cell.replace("\n", " / ")


def table_text(columns: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Render a table as one line per row with cells joined by ``" | "``."""
    lines = [" | ".join(_text_cell(c) for c in columns)]
    lines.extend(" | ".join(_text_cell(c) for c in row) for row in rows)
    return "\n".join(lines)


def _md_cell(cell: str) -> str:
    return cell.replace("|", "\\|").replace("\n", "<br>")


def table_markdown(columns: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Render a table as a GitHub-style pipe table."""
    head = "| " + " | ".join(_md_cell(c) for c in columns) + " |"
    rule = "|" + "|".join("---" for _ in columns) + "|"
    body = ["| " + " | ".join(_md_cell(c) for c in row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def join_blocks(parts: Sequence[str]) -> str:
    """Join rendered blocks with one blank line between them."""
    return "\n\n".join(parts)
