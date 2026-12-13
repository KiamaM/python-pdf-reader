"""Option objects that control how a PDF is read."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Column:
    """One expected column, optionally with fixed horizontal bounds.

    ``x0`` and ``x1`` are in points from the left page edge. ``anchor`` marks
    the column whose empty cell means the row continues the previous one.
    """

    name: str
    x0: float | None = None
    x1: float | None = None
    anchor: bool = False

    def __post_init__(self) -> None:
        if (self.x0 is None) != (self.x1 is None):
            raise ValueError(f"column {self.name!r}: give both x0 and x1 or neither")
        if self.x0 is not None and self.x1 is not None and not self.x0 < self.x1:
            raise ValueError(f"column {self.name!r}: x0 must be less than x1")


@dataclass(frozen=True)
class HeaderSpec:
    """How the header row is matched and how its repeats are treated."""

    match: Literal["auto", "exact", "majority", "none"] = "auto"
    repeated: bool = True

    def __post_init__(self) -> None:
        if self.match not in ("auto", "exact", "majority", "none"):
            raise ValueError(f"unknown header match mode {self.match!r}")


@dataclass(frozen=True)
class FooterSpec:
    """How page footers are recognised and removed."""

    patterns: Sequence[str | re.Pattern[str]] = ()
    geometric: bool = True
    repeated: bool = True
    min_pages: int = 2
    strip_glyphs: bool = True

    def __post_init__(self) -> None:
        if self.min_pages < 1:
            raise ValueError("min_pages must be at least 1")


@dataclass(frozen=True)
class StitchSpec:
    """How rows split across pages are joined."""

    mode: Literal["auto", "fill", "anchor", "none"] = "auto"
    carry_across_empty_pages: bool = True

    def __post_init__(self) -> None:
        if self.mode not in ("auto", "fill", "anchor", "none"):
            raise ValueError(f"unknown stitch mode {self.mode!r}")


@dataclass(frozen=True)
class Tolerances:
    """Geometry tolerances in points. ``None`` means derive from the page."""

    edge_slack_pt: float = 1.0
    band_ndigits: int = 1
    centred_tol_pt: float | None = None
    row_gap_pt: float | None = None
    gutter_pt: float | None = None

    def __post_init__(self) -> None:
        if self.edge_slack_pt < 0:
            raise ValueError("edge_slack_pt must not be negative")
        for label, value in (
            ("centred_tol_pt", self.centred_tol_pt),
            ("row_gap_pt", self.row_gap_pt),
            ("gutter_pt", self.gutter_pt),
        ):
            if value is not None and value <= 0:
                raise ValueError(f"{label} must be positive")


@dataclass(frozen=True)
class ReadOptions:
    """All settings for ``read_pdf``; every field has a working default."""

    columns: Sequence[str | Column] | None = None
    grid: Literal["auto", "cells", "text"] = "auto"
    header: HeaderSpec = field(default_factory=HeaderSpec)
    footer: FooterSpec = field(default_factory=FooterSpec)
    stitch: StitchSpec = field(default_factory=StitchSpec)
    tolerances: Tolerances = field(default_factory=Tolerances)
    include_text: bool = True
    line_join: str = " "
    skip_title_band: bool = True
    undefined_glyph: str = "(cid:{cid})"

    def __post_init__(self) -> None:
        if self.grid not in ("auto", "cells", "text"):
            raise ValueError(f"unknown grid mode {self.grid!r}")
        if self.columns is not None:
            names = [c if isinstance(c, str) else c.name for c in self.columns]
            if not names:
                raise ValueError("columns must not be empty")
            if len(set(names)) != len(names):
                raise ValueError("column names must be unique")
            anchors = [c for c in self.columns if isinstance(c, Column) and c.anchor]
            if len(anchors) > 1:
                raise ValueError("at most one column can be the anchor")
        try:
            self.undefined_glyph.format(cid=0)
        except (KeyError, IndexError, ValueError) as exc:
            raise ValueError("undefined_glyph may only use the {cid} field") from exc


def resolve_columns(options: ReadOptions) -> list[Column] | None:
    """Return the expected columns as ``Column`` objects, or ``None``."""
    if options.columns is None:
        return None
    return [Column(c) if isinstance(c, str) else c for c in options.columns]
