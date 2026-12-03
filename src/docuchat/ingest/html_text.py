"""HTML a texto con html.parser (stdlib): sin scripts ni estilos, bloques en líneas."""

from html.parser import HTMLParser

from docuchat.ingest.cleaning import normalize_whitespace

SKIP_TAGS = frozenset({"script", "style", "head", "title"})
BLOCK_TAGS = frozenset(
    {"p", "div", "br", "li", "tr", "table", "ul", "ol", "blockquote"}
    | {f"h{i}" for i in range(1, 7)}
)
CELL_TAGS = frozenset({"td", "th"})


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")
        elif tag in CELL_TAGS:
            self.parts.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    """Texto visible del HTML, con un salto de línea por bloque y celdas separadas por ' | '."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    lines = []
    for line in "".join(parser.parts).replace("\xa0", " ").split("\n"):
        line = " ".join(line.split())
        if line.startswith("| "):
            line = line[2:]
        lines.append(line)
    return normalize_whitespace("\n".join(lines))
