"""A tiny PDF writer for tests: text, filled rectangles and nothing else.

It uses only the standard library and the built-in Helvetica font, so every
test builds its PDF in memory.
"""

from __future__ import annotations

# fmt: off
_WIDTHS = {
    " ": 278, "!": 278, ",": 278, ".": 278, ":": 278, "/": 278, "-": 333,
    "(": 333, ")": 333, "0": 556, "1": 556, "2": 556, "3": 556, "4": 556,
    "5": 556, "6": 556, "7": 556, "8": 556, "9": 556,
    "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778,
    "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722,
    "O": 778, "P": 667, "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722,
    "V": 667, "W": 944, "X": 667, "Y": 667, "Z": 611,
    "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556,
    "h": 556, "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556,
    "o": 556, "p": 556, "q": 556, "r": 333, "s": 500, "t": 278, "u": 556,
    "v": 500, "w": 722, "x": 500, "y": 500, "z": 500,
}
# fmt: on

LINE_PITCH = 12.0


def text_width(text: str, size: float = 10.0) -> float:
    """Return the width of ``text`` in points for Helvetica."""
    return sum(_WIDTHS[ch] for ch in text) * size / 1000


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class PageDraw:
    """Drawing commands for one page."""

    def __init__(self, width: float, height: float) -> None:
        self.width = width
        self.height = height
        self._ops: list[str] = []

    def rect(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        rgb: tuple[float, float, float] = (1.0, 1.0, 1.0),
    ) -> None:
        """Fill the rectangle from (x0, y0) to (x1, y1)."""
        r, g, b = rgb
        self._ops.append(f"{r} {g} {b} rg {x0} {y0} {x1 - x0} {y1 - y0} re f")

    def text(self, x: float, y: float, s: str, size: float = 10.0) -> None:
        """Draw ``s`` with its baseline at ``y`` using one text-show operation."""
        self._ops.append(
            f"0 0 0 rg BT /F1 {size} Tf 1 0 0 1 {x} {y} Tm ({_escape(s)}) Tj ET"
        )

    def text_runs(
        self, y: float, runs: list[tuple[float, str]], size: float = 10.0
    ) -> None:
        """Draw several ``(x, text)`` runs on one baseline, each its own text-show."""
        for x, s in runs:
            self.text(x, y, s, size)

    def text_centred(self, y: float, s: str, size: float = 10.0) -> None:
        """Draw ``s`` centred between the page edges."""
        self.text((self.width - text_width(s, size)) / 2, y, s, size)

    def grid_row(
        self,
        y_top: float,
        x_edges: list[float],
        cells: list[str | list[str]],
        fill: tuple[float, float, float] = (1.0, 1.0, 1.0),
        height: float | None = None,
    ) -> float:
        """Draw one table row of filled cells with its text; return its bottom y."""
        lines = [[c] if isinstance(c, str) else list(c) for c in cells]
        tallest = max(len(parts) for parts in lines)
        size = height if height is not None else max(18.0, LINE_PITCH * tallest + 6)
        bottom = y_top - size
        for index, parts in enumerate(lines):
            left, right = x_edges[index], x_edges[index + 1]
            self.rect(left, bottom, right, y_top, fill)
            for number, part in enumerate(parts):
                if part:
                    self.text(left + 4, y_top - 13 - LINE_PITCH * number, part)
        return bottom

    def stream(self) -> bytes:
        """Return the page content stream."""
        return "\n".join(self._ops).encode("latin-1")


class Doc:
    """A PDF document built page by page."""

    def __init__(self, width: float = 612, height: float = 792) -> None:
        self.width = width
        self.height = height
        self._pages: list[PageDraw] = []

    def page(self) -> PageDraw:
        """Add a blank page and return it for drawing."""
        draw = PageDraw(self.width, self.height)
        self._pages.append(draw)
        return draw

    def to_bytes(self) -> bytes:
        """Serialise the document."""
        count = len(self._pages)
        kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(count))
        objects: list[bytes] = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Kids [{kids}] /Count {count} >>".encode("latin-1"),
            (
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
                b"/Encoding /WinAnsiEncoding >>"
            ),
        ]
        for index, draw in enumerate(self._pages):
            content = draw.stream()
            objects.append(
                (
                    f"<< /Type /Page /Parent 2 0 R "
                    f"/MediaBox [0 0 {self.width} {self.height}] "
                    f"/Resources << /Font << /F1 3 0 R >> >> "
                    f"/Contents {5 + 2 * index} 0 R >>"
                ).encode("latin-1")
            )
            objects.append(
                f"<< /Length {len(content)} >>\nstream\n".encode("latin-1")
                + content
                + b"\nendstream"
            )
        out = bytearray(b"%PDF-1.4\n")
        offsets: list[int] = []
        for number, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += f"{number} 0 obj\n".encode("latin-1") + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n".encode("latin-1")
        out += b"0000000000 65535 f \n"
        for offset in offsets:
            out += f"{offset:010d} 00000 n \n".encode("latin-1")
        out += (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n"
        ).encode("latin-1")
        return bytes(out)
