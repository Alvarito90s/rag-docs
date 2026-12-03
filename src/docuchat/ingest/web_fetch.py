"""Descarga de páginas web con httpx: límite de tamaño, solo HTML (spec 190)."""

from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from docuchat.config import Settings
from docuchat.ingest.web_page import decode_html, extract_page

HTML_TYPES = ("text/html", "application/xhtml+xml")


class WebFetchError(Exception):
    """No se pudo obtener texto de la URL (el mensaje explica el motivo)."""


class InvalidURLError(WebFetchError):
    """La URL no es http(s) con host."""


@dataclass(frozen=True)
class FetchedPage:
    """Página descargada: URL final (tras redirecciones), título y texto."""

    url: str
    title: str
    text: str


def check_url(url: str) -> str:
    """La URL sin espacios; InvalidURLError si no es http(s) con host."""
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InvalidURLError(f"URL no válida: {url}")
    return url


def fetch_page(url: str, settings: Settings, client: httpx.Client | None = None) -> FetchedPage:
    """Descarga la página y extrae su contenido principal; WebFetchError si no se puede."""
    url = check_url(url)
    max_bytes = settings.web_max_mb * 1024 * 1024
    own = client is None
    http = client or httpx.Client()
    try:
        with http.stream(
            "GET",
            url,
            follow_redirects=True,
            timeout=settings.request_timeout,
            headers={"User-Agent": settings.web_user_agent},
        ) as response:
            if response.status_code >= 400:
                raise WebFetchError(f"HTTP {response.status_code}")
            content_type = response.headers.get("content-type", "").split(";")[0].strip()
            if content_type.lower() not in HTML_TYPES:
                raise WebFetchError(f"no es una página HTML ({content_type or 'sin tipo'})")
            body = bytearray()
            for piece in response.iter_bytes():
                body.extend(piece)
                if len(body) > max_bytes:
                    raise WebFetchError(f"supera {settings.web_max_mb} MB")
            final_url = str(response.url)
            charset = response.charset_encoding
    except httpx.HTTPError as e:
        raise WebFetchError(f"no se pudo descargar: {type(e).__name__}") from e
    finally:
        if own:
            http.close()
    title, text = extract_page(decode_html(bytes(body), charset))
    if not text:
        raise WebFetchError("la página no tiene texto")
    return FetchedPage(url=final_url, title=title, text=text)
