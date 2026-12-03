"""Tests del rediseño visual (200): 404 en HTML, UI sin recursos externos y copias exactas."""

import re
from pathlib import Path

import pytest
from starlette.requests import Request
from starlette.testclient import TestClient

from docuchat.api.errors import wants_html_404
from docuchat.api.routes_web import static_url

PROJECT = Path(__file__).resolve().parents[2]
API = PROJECT / "src" / "docuchat" / "api"
ASSETS_200 = PROJECT / "tasks" / "assets" / "200"
NUEVOS = {
    "_icons.html": API / "templates" / "_icons.html",
    "_macros.html": API / "templates" / "_macros.html",
    "404.html": API / "templates" / "404.html",
    "common.js": API / "static" / "common.js",
    "markdown.js": API / "static" / "markdown.js",
    "render.js": API / "static" / "render.js",
    "composer.js": API / "static" / "composer.js",
    "conversations.js": API / "static" / "conversations.js",
    "documents.js": API / "static" / "documents.js",
    "indexed.js": API / "static" / "indexed.js",
}


def make_request(path: str, accept: str = "*/*") -> Request:
    scope = {"type": "http", "path": path, "headers": [(b"accept", accept.encode())]}
    return Request(scope)


@pytest.mark.parametrize(
    ("path", "accept", "esperado"),
    [
        ("/indexed/nope.pdf", "*/*", True),
        ("/no-existe", "text/html,application/xhtml+xml", True),
        ("/no-existe", "application/json", False),
        ("/api/nada", "text/html", False),
        ("/files/nada.pdf", "text/html", False),
        ("/ui/ingest/nada", "text/html", False),
        ("/static/nada.css", "text/html", False),
    ],
)
def test_wants_html_404(path: str, accept: str, esperado: bool) -> None:
    assert wants_html_404(make_request(path, accept)) is esperado


def test_indexed_404_html(ingested: TestClient) -> None:
    resp = ingested.get("/indexed/no_existe.pdf")
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith("text/html")
    assert "Documento no indexado" in resp.text
    assert "Volver a Preguntar" in resp.text and 'href="/documents"' in resp.text


def test_api_y_archivos_siguen_en_json(client: TestClient) -> None:
    resp = client.get("/files/nada.pdf", headers={"accept": "text/html"})
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Documento no encontrado"
    assert client.get("/api/ingest/nada").json()["detail"] == "Ingesta no encontrada"


def test_titulos_y_pagina_activa(client: TestClient) -> None:
    assert "<title>DocuChat Local</title>" in client.get("/").text
    page = client.get("/documents").text
    assert "<title>Documentos · DocuChat Local</title>" in page
    assert 'href="/documents" aria-current="page"' in page


def test_scripts_de_la_pagina(client: TestClient) -> None:
    page = client.get("/").text
    for name in ("common.js", "markdown.js", "render.js", "conversations.js", "composer.js"):
        assert f"static/{name}" in page
        assert client.get(f"/static/{name}").status_code == 200


def test_sin_urls_externas() -> None:
    for path in [
        *API.glob("templates/*.html"),
        *API.glob("static/*.js"),
        *API.glob("static/*.css"),
    ]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://(?!127\.0\.0\.1|localhost)[\w-]+\.", text), path.name


def test_copias_exactas_200() -> None:
    for nombre, destino in NUEVOS.items():
        assert (ASSETS_200 / nombre).read_bytes() == destino.read_bytes(), (
            f"{nombre} difiere de tasks/assets/200/"
        )


def test_static_url_versionada() -> None:
    url = static_url("app.js")
    mtime = (API / "static" / "app.js").stat().st_mtime_ns
    assert url == f"/static/app.js?v={mtime}"
    assert static_url("no_existe.js") == "/static/no_existe.js?v=0"


def test_paginas_usan_urls_versionadas(client: TestClient) -> None:
    page = client.get("/").text
    assert re.search(r'src="/static/app\.js\?v=\d+"', page)
    assert re.search(r'href="/static/style\.css\?v=\d+"', page)


def test_favicon(client: TestClient) -> None:
    page = client.get("/").text
    assert re.search(
        r'<link rel="icon" type="image/svg\+xml" href="/static/favicon\.svg\?v=\d+">', page
    )
    resp = client.get("/static/favicon.svg")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("image/svg+xml")
