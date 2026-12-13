# pdfsense

Its output matches that of LLM readers or human readers. It's intuitive and dynamic. It can read just about any type. Rows spanning multiple pages and it can tell it's the same row. PDFs whose tabular structure is unclear. PDFs are meant for human readers but this one does the job.

## What it does

- Returns paragraphs and tables together, in reading order (`Document.blocks`).
- Finds the columns of a ruled table with no options, and of an unruled table from the gutters between its text.
- Accepts explicit columns, by label or by `x0`/`x1` bounds, that override what it finds.
- Reads tables that have no ruling lines, and does not mistake prose for a table.
- Rejoins a row split across pages, by cell shading or by an empty first cell.
- Joins the lines of a wrapped cell back into one value.
- Drops repeated header rows and page footers (page numbers, generated-by lines).
- Renders a document or table as plain text.
- Renders a document or table as Markdown, escaping `|` and newlines.
- Returns rows as records with unique keys, even for repeated or empty column names.
- Returns an empty result for a page that has no text (a scanned page).
- Reads a path, bytes or an open binary file the same way.

## Install

```
python3 -m pip install pdfsense
```

## Quick start

```python
from pdfsense import read_pdf, read_table

doc = read_pdf("file.pdf")
print(doc.to_markdown())

table = read_table("file.pdf")      # exactly one table, else TableCountError
for record in table.to_records():
    print(record)
```

`read_pdf(source, options=None, *, pages=None, password="")` returns a `Document`.
`source` is a path, an `os.PathLike`, bytes or a binary file object. `pages` is an
iterable of zero-based page numbers (default: all).

## Outputs

A table of two rows renders as text:

```
Item | Qty
Widget A | 12
Widget B | 7
```

and as Markdown:

```
| Item | Qty |
|---|---|
| Widget A | 12 |
| Widget B | 7 |
```

In a document, blocks are separated by a blank line. In text, a newline inside a
cell becomes ` / `; in Markdown, `|` becomes `\|` and a newline becomes `<br>`.
`Table.to_records()` returns one dict per row. Repeated names become `Name`,
`Name_2`, `Name_3`; an empty name becomes `column_<i>` (zero-based).
`Table.traces` holds each row's page, vertical span, fill and source lines.

## Overrides

Pass a `ReadOptions` to `read_pdf` or `read_table`. All fields are optional.

| Field | Default | Meaning |
|---|---|---|
| `columns` | `None` | Names or `Column(name, x0=None, x1=None, anchor=False)`; `x0` and `x1` are given together. |
| `grid` | `"auto"` | `"cells"` for rectangles, `"text"` for text positions. |
| `header` | `HeaderSpec()` | `match` is `"auto"`, `"exact"`, `"majority"` or `"none"`; `repeated=True` drops repeats. |
| `footer` | `FooterSpec()` | `patterns=()`, `geometric=True`, `repeated=True`, `min_pages=2`, `strip_glyphs=True`. |
| `stitch` | `StitchSpec()` | `mode` is `"auto"`, `"fill"`, `"anchor"` or `"none"`; `carry_across_empty_pages=True`. |
| `tolerances` | `Tolerances()` | `edge_slack_pt=1.0`, `band_ndigits=1`, `centred_tol_pt`, `row_gap_pt`, `gutter_pt`. |
| `include_text` | `True` | `False` keeps only tables. |
| `line_join` | `" "` | Separator between the lines of one cell. |
| `skip_title_band` | `True` | Treat leading one-rectangle bands as titles. |
| `undefined_glyph` | `"(cid:{cid})"` | Text for a glyph with no mapping; only `{cid}` is allowed. |

## Errors

`HeaderMismatchError`, `ColumnMismatchError` and `TableCountError` derive from
`PdfReadError`, which is a `ValueError`. A file pdfminer cannot read raises
`PdfReadError` with the original error as `__cause__`. A source of the wrong type
raises `TypeError`; an invalid option raises `ValueError`.

## Limits

- Text-based PDFs only; a scanned or image-only page needs OCR first.
- Rotated text and multi-column article flow are out of scope for 0.1.0.
- Right-aligned number columns in unruled tables may need `Column.x0`/`x1`.
- Table rows must be spaced within 1.5 line heights.
- A table continuing onto an unruled page with inferred columns needs at least 3 lines there.
- `Column.x0`/`x1` apply to unruled (text) tables.
- A text row with an empty first (anchor) cell continues the previous row.
- Footer `patterns` are regular expressions matched against the raw text, the single-space-normalised text and the text with whitespace removed.
- `FooterSpec.strip_glyphs=False` drops whole lines that hold footer text.

## License

MIT, see `LICENSE`.
