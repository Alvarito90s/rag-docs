"""Tests de la spec 190: descargar páginas web y añadirlas al índice."""

from pathlib import Path
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from docuchat.api.app import Services
from docuchat.config import Settings
from docuchat.ingest.web_fetch import FetchedPage, WebFetchError, fetch_page

PROJECT = Path(__file__).resolve().parents[2]
ASSETS_190 = PROJECT / "tasks" / "assets" / "200"  # rediseño de la UI (200)
TEMPLATES = PROJECT / "src" / "docuchat" / "api" / "templates"
HTML = "<html><head><title>Blog</title></head><body><article><p>Texto del post.</p></article>"


def client_for(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def html_response(body: str = HTML) -> httpx.Response:
    return httpx.Response(200, text=body, headers={"content-type": "text/html; charset=utf-8"})


def test_fetch_ok(api_settings: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/inicio":
            return httpx.Response(301, headers={"location": "https://ejemplo.com/final"})
        assert request.headers["user-agent"].startswith("DocuChat-Local")
        return html_response()

    page = fetch_page("https://ejemplo.com/inicio", api_settings, client_for(handler))
    assert page.url == "https://ejemplo.com/final"
    assert page.title == "Blog" and page.text == "Texto del post."


@pytest.mark.parametrize(
    ("url", "response", "reason"),
    [
        ("ftp://a.com", None, "URL no válida"),
        ("notaurl", None, "URL no válida"),
        ("https://a.com", httpx.Response(404), "HTTP 404"),
        (
            "https://a.com",
            httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"}),
            "no es una página HTML",
        ),
        ("https://a.com", "grande", "supera"),
    ],
)
def test_fetch_errores(api_settings: Settings, url: str, response: Any, reason: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if response == "grande":
            return html_response("<p>" + "x" * (1024 * 1024 + 10) + "</p>")
        assert isinstance(response, httpx.Response)
        return response

    settings = api_settings.model_copy(update={"web_max_mb": 1})
    with pytest.raises(WebFetchError, match=reason):
        fetch_page(url, settings, client_for(handler))


@pytest.fixture()
def fake_fetch(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def fake(url: str, settings: Settings) -> FetchedPage:
        calls.append(url)
        if "falla" in url:
            raise WebFetchError("HTTP 500")
        if not url.startswith("http"):
            from docuchat.ingest.web_fetch import check_url

            check_url(url)
        return FetchedPage("https://ejemplo.com/blog", "Blog", "Texto del post.")

    monkeypatch.setattr("docuchat.api.routes_web_pages.fetch_page", fake)
    return calls


def test_api_web(client: TestClient, services: Services, fake_fetch: list[str]) -> None:
    data = client.post("/api/web", json={"url": "https://ejemplo.com/blog"}).json()
    assert data["source"] == "web/ejemplo.com-blog.md"
    saved = services.settings.documents_dir / "web" / "ejemplo.com-blog.md"
    assert "Fuente: https://ejemplo.com/blog" in saved.read_text(encoding="utf-8")
    assert data["job"] is not None
    services.jobs.wait(data["job"]["id"])
    assert "web/ejemplo.com-blog.md" in [d["source"] for d in client.get("/api/documents").json()]


def test_api_web_error(client: TestClient, fake_fetch: list[str]) -> None:
    resp = client.post("/api/web", json={"url": "https://falla.com"})
    assert resp.status_code == 502 and resp.json()["detail"] == "HTTP 500"
    assert client.post("/api/web", json={"url": "notaurl"}).status_code == 422


def test_ui_web(client: TestClient, services: Services, fake_fetch: list[str]) -> None:
    ok = client.post("/ui/web", data={"url": "https://ejemplo.com/blog"})
    assert "Subidos: web/ejemplo.com-blog.md" in ok.text
    latest = services.jobs.latest()
    assert latest is not None
    services.jobs.wait(latest.id)
    bad = client.post("/ui/web", data={"url": "https://falla.com"})
    assert bad.status_code == 200
    assert "https://falla.com: HTTP 500" in bad.text


def test_documents_formulario_web(client: TestClient) -> None:
    page = client.get("/documents").text
    assert 'hx-post="/ui/web"' in page and 'type="url"' in page


def test_copias_exactas_190() -> None:
    assert (ASSETS_190 / "documents.html").read_bytes() == (
        TEMPLATES / "documents.html"
    ).read_bytes()


def test_defaults(api_settings: Settings) -> None:
    assert api_settings.web_max_mb == 5
    assert api_settings.web_dir == "web"
    assert api_settings.web_user_agent.startswith("DocuChat-Local")
