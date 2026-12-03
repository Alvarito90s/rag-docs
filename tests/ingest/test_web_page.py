"""Tests de la spec 190: extracción de páginas web a Markdown."""

from datetime import UTC, datetime
from pathlib import Path

from docuchat.ingest.text_loader import load_markdown
from docuchat.ingest.web_page import decode_html, extract_page, to_markdown, web_source_name

PAGE = """<html><head><title>Mi  post</title><style>x{}</style></head><body>
<nav><a>Inicio</a></nav><header>Cabecera del sitio</header>
<article><header><h1>Titular</h1></header><p>Primer &amp; párrafo.</p>
<script>alert(1)</script></article><footer>Pie del sitio</footer></body></html>"""


def test_extract_article() -> None:
    title, text = extract_page(PAGE)
    assert title == "Mi post"
    assert "# Titular" in text and "Primer & párrafo." in text
    for fuera in ("Inicio", "Cabecera del sitio", "Pie del sitio", "alert", "x{}"):
        assert fuera not in text


def test_markdown(tmp_path: Path) -> None:
    html = "<main><h1>A</h1><p>intro</p><h2>B</h2><ul><li>x</li><li>y</li></ul><h3>C</h3></main>"
    title, text = extract_page(html)
    lines = text.splitlines()
    assert "# A" in lines and "## B" in lines and "**C**" in lines
    assert "- x" in lines and "- y" in lines
    path = tmp_path / "p.md"
    path.write_text(to_markdown("https://a.com/x", title, text, datetime.now(UTC)))
    assert "B" in [p.heading for p in load_markdown(path)]


def test_sin_article() -> None:
    title, text = extract_page("<body><nav>menu</nav><h1>Hola</h1><p>texto</p></body>")
    assert title == "Hola"
    assert "texto" in text and "menu" not in text


def test_web_source_name() -> None:
    assert web_source_name("https://Ejemplo.com/blog/Mi-Post?x=1#a") == (
        "web/ejemplo.com-blog-mi-post.md"
    )
    assert web_source_name("https://a.com/") == "web/a.com.md"
    assert web_source_name("https://es.wikipedia.org/wiki/Generaci%C3%B3n_aumentada") == (
        "web/es.wikipedia.org-wiki-generacion-aumentada.md"
    )
    long = web_source_name("https://a.com/" + "palabra/" * 40)
    assert long.startswith("web/") and long.endswith(".md")
    assert len(long) <= len("web/") + 80 + len(".md")


def test_to_markdown() -> None:
    md = to_markdown("https://a.com/x", "Título", "cuerpo", datetime(2026, 11, 27, tzinfo=UTC))
    assert md.startswith("# Título\n\nFuente: https://a.com/x\nDescargado: 2026-11-27")
    assert md.rstrip().endswith("cuerpo")


def test_decode_html() -> None:
    assert decode_html("é".encode("latin-1"), "latin-1") == "é"
    meta = '<meta charset="windows-1252"><p>café</p>'.encode("cp1252")
    assert "café" in decode_html(meta, None)
    assert decode_html("ñ".encode(), None) == "ñ"


def test_heuristica_atributos() -> None:
    html = (
        '<html class="vector-toc-available menu-x"><body><main>'
        '<div class="vector-dropdown mw-portlet-lang"><ul><li>English</li></ul></div>'
        '<div aria-hidden="true">oculto</div><div role="navigation">migas</div>'
        '<input type="checkbox" class="menu">'
        '<div class="page-content-with-sidebar"><p>Texto real.</p></div>'
        "</main></body></html>"
    )
    _, text = extract_page(html)
    assert "Texto real." in text
    for fuera in ("English", "oculto", "migas"):
        assert fuera not in text


def test_sin_texto_repite_sin_atributos() -> None:
    _, text = extract_page('<body><div class="menu"><p>Solo esto.</p></div></body>')
    assert text == "Solo esto."
