"""Página 404 en HTML para la navegación web; la API y los archivos siguen en JSON."""

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

# Prefijos que responden siempre en JSON: API, fragmentos HTMX, archivos y estáticos.
JSON_PREFIXES = ("/api/", "/ui/", "/files/", "/static/")


def wants_html_404(request: Request) -> bool:
    """True si el 404 es de una página web: /indexed/… o un navegador que pide HTML."""
    path = request.url.path
    if path.startswith(JSON_PREFIXES):
        return False
    if path.startswith("/indexed/"):
        return True
    return "text/html" in request.headers.get("accept", "")


def install_html_404(app: FastAPI, templates: Jinja2Templates) -> None:
    """Registra el manejador: 404.html con el mismo código y el detail literal."""

    async def handler(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, StarletteHTTPException)
        if exc.status_code != 404 or not wants_html_404(request):
            return await http_exception_handler(request, exc)
        detail = exc.detail if exc.detail != "Not Found" else "Página no encontrada"
        return templates.TemplateResponse(
            request,
            "404.html",
            {"detail": detail, "path": request.url.path},
            status_code=404,
        )

    app.add_exception_handler(StarletteHTTPException, handler)
