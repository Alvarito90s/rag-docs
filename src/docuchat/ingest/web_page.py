"""Páginas web a Markdown: contenido principal, título y nombre de archivo (spec 190)."""

import re
import unicodedata
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

from docuchat.ingest.cleaning import normalize_whitespace

SKIP_ALWAYS = frozenset(
    {"script", "style", "noscript", "template", "svg", "iframe", "nav", "aside", "form", "head"}
)
SKIP_OUTSIDE_CONTENT = frozenset({"header", "footer"})  # dentro de <article> sí cuentan
CONTENT_TAGS = ("article", "main")
BLOCK_TAGS = frozenset({"p", "div", "tr", "blockquote", "section", "table", "ul", "ol"})
VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
)
SKIP_ROLES = frozenset({"navigation", "banner", "contentinfo", "complementary", "search", "menu"})
# Palabras de class/id que marcan menús y adornos (a la manera de readability)...
SKIP_NAME_TOKENS = frozenset(
    {
        "nav",
        "navbar",
        "menu",
        "dropdown",
        "sidebar",
        "breadcrumb",
        "breadcrumbs",
        "cookie",
        "cookies",
        "share",
        "social",
        "portlet",
        "toc",
        "editsection",
        "skip",
        "popup",
        "modal",
    }
)
# ...salvo si también parecen contenido ("page-content-with-sidebar" no se descarta)
KEEP_NAME_TOKENS = frozenset({"content", "article", "main", "body", "post", "entry", "text"})
NEVER_SKIP_BY_ATTRS = frozenset({"html", "body", *("article", "main")})
MAX_SLUG = 80
META_CHARSET_RE = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?([A-Za-z0-9_\-]+)""", re.I)
EMPTY_LINE_RE = re.compile(r"^(#{1,2}|-|\*\*\*\*|\|)$")


def decode_html(content: bytes, header_charset: str | None) -> str:
    """Texto del HTML con el charset de la cabecera, del <meta> o UTF-8."""
    charset = header_charset
    if not charset:
        match = META_CHARSET_RE.search(content[:2048])
        charset = match.group(1).decode("ascii") if match else "utf-8"
    try:
        return content.decode(charset, errors="replace")
    except LookupError:
        return content.decode("utf-8", errors="replace")


def skip_by_attrs(attrs: list[tuple[str, str | None]]) -> bool:
    """Elementos ocultos o de navegación según role, aria-hidden, hidden, class o id."""
    values = dict(attrs)
    if "hidden" in values or values.get("aria-hidden") == "true":
        return True
    if (values.get("role") or "").lower() in SKIP_ROLES:
        return True
    names = f"{values.get('class') or ''} {values.get('id') or ''}".lower()
    tokens = set(re.split(r"[\s_\-]+", names))
    return bool(tokens & SKIP_NAME_TOKENS) and not tokens & KEEP_NAME_TOKENS


class _PageParser(HTMLParser):
    def __init__(self, use_attrs: bool = True) -> None:
        super().__init__(convert_charrefs=True)
        self._use_attrs = use_attrs
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self.buffers: dict[str, list[str]] = {"body": [], "article": [], "main": []}
        self._depth = {"skip": 0, "article": 0, "main": 0, "title": 0, "h1": 0}
        self._stack: list[tuple[str, bool]] = []  # (etiqueta abierta, si se descarta)
        self._h1_done = False

    def _in_content(self) -> bool:
        return self._depth["article"] > 0 or self._depth["main"] > 0

    def _skips(self, tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        if tag in SKIP_ALWAYS or (tag in SKIP_OUTSIDE_CONTENT and not self._in_content()):
            return True
        return self._use_attrs and tag not in NEVER_SKIP_BY_ATTRS and skip_by_attrs(attrs)

    def _emit(self, text: str) -> None:
        if self._depth["skip"]:
            return
        self.buffers["body"].append(text)
        for name in CONTENT_TAGS:
            if self._depth[name]:
                self.buffers[name].append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self._depth["title"] += 1
        if tag in VOID_TAGS:
            if tag == "br":
                self._emit("\n")
            return
        skipped = self._skips(tag, attrs)
        self._stack.append((tag, skipped))
        if skipped:
            self._depth["skip"] += 1
            return
        if tag in CONTENT_TAGS:
            self._depth[tag] += 1
        if tag == "h1" and not self._h1_done and not self._depth["skip"]:
            self._depth["h1"] += 1
        if tag == "h1":
            self._emit("\n# ")
        elif tag == "h2":
            self._emit("\n## ")
        elif tag in {"h3", "h4", "h5", "h6"}:
            self._emit("\n**")
        elif tag == "li":
            self._emit("\n- ")
        elif tag in {"td", "th"}:
            self._emit(" | ")
        elif tag in BLOCK_TAGS:
            self._emit("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._depth["title"] = max(0, self._depth["title"] - 1)
        if tag in VOID_TAGS:
            return
        index = next(
            (i for i in range(len(self._stack) - 1, -1, -1) if self._stack[i][0] == tag), None
        )
        if index is None:
            return  # cierre sin apertura: se ignora
        closed = self._stack[index:]
        del self._stack[index:]
        for name, skipped in reversed(closed):  # también los que quedaron sin cerrar
            if skipped:
                self._depth["skip"] -= 1
            elif name in CONTENT_TAGS and self._depth[name]:
                self._depth[name] -= 1
        if closed[0][1]:
            return
        if tag in {"h3", "h4", "h5", "h6"}:
            self._emit("**\n")
        elif tag in {"h1", "h2"} or tag in BLOCK_TAGS:
            self._emit("\n")
        if tag == "h1" and self._depth["h1"]:
            self._depth["h1"] = 0
            self._h1_done = True

    def handle_data(self, data: str) -> None:
        if self._depth["title"]:
            self.title_parts.append(data)
        if self._depth["skip"]:
            return
        if self._depth["h1"]:
            self.h1_parts.append(data)
        self._emit(data)


def _clean(parts: list[str]) -> str:
    lines = []
    for raw in "".join(parts).replace("\xa0", " ").split("\n"):
        line = " ".join(raw.split())
        if line.startswith("| "):
            line = line[2:]
        if line and not EMPTY_LINE_RE.match(line):
            lines.append(line)
        elif not line:
            lines.append("")
    return normalize_whitespace("\n".join(lines))


def _parse(html: str, use_attrs: bool) -> tuple[str, str]:
    parser = _PageParser(use_attrs)
    parser.feed(html)
    parser.close()
    title = " ".join("".join(parser.title_parts).split()) or " ".join(
        "".join(parser.h1_parts).split()
    )
    for name in (*CONTENT_TAGS, "body"):
        text = _clean(parser.buffers[name])
        if text:
            return title, text
    return title, ""


def extract_page(html: str) -> tuple[str, str]:
    """(título, texto en Markdown) del contenido principal: <article>, <main> o <body>.

    Descarta menús por etiqueta, role, aria-hidden y nombres de class/id. Si eso deja la
    página vacía, repite sin mirar los atributos.
    """
    title, text = _parse(html, use_attrs=True)
    if text:
        return title, text
    return _parse(html, use_attrs=False)


def web_source_name(url: str, web_dir: str = "web") -> str:
    """'web/<host>-<ruta>.md' en minúsculas, sin consulta ni fragmento, de 80 caracteres o menos."""
    parts = urlsplit(url)
    raw = f"{parts.hostname or ''}{unquote(parts.path)}".lower()
    raw = "".join(c for c in unicodedata.normalize("NFKD", raw) if not unicodedata.combining(c))
    slug = re.sub(r"[^a-z0-9.]+", "-", raw).strip("-.")[:MAX_SLUG].strip("-.")
    return f"{web_dir}/{slug or 'pagina'}.md"


def to_markdown(url: str, title: str, text: str, fetched_at: datetime) -> str:
    """Documento Markdown con título, URL de origen y fecha de descarga."""
    heading = title or url
    return f"# {heading}\n\nFuente: {url}\nDescargado: {fetched_at.date().isoformat()}\n\n{text}\n"
