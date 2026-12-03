"""Rutas para añadir páginas web por URL: POST /api/web y POST /ui/web (spec 190)."""

import os
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from docuchat.api.app import Services, ServicesDep
from docuchat.api.jobs import JobRunningError, job_to_dict
from docuchat.api.routes_upload import BUSY
from docuchat.api.routes_web import TEMPLATES
from docuchat.ingest.web_fetch import InvalidURLError, WebFetchError, fetch_page
from docuchat.ingest.web_page import to_markdown, web_source_name

router = APIRouter()


class WebRequest(BaseModel):
    """Cuerpo de POST /api/web."""

    url: str = Field(min_length=1, max_length=2048)
    ingest: bool = True


def add_web_page(services: Services, url: str, ingest: bool) -> dict[str, object]:
    """Descarga la página, la guarda como Markdown en documents_dir/web y lanza la ingesta."""
    settings = services.settings
    page = fetch_page(url, settings)
    source = web_source_name(page.url, settings.web_dir)
    target = settings.documents_dir / source
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f".{target.name}.part")
    content = to_markdown(page.url, page.title, page.text, datetime.now(UTC))
    partial.write_text(content, encoding="utf-8")
    os.replace(partial, target)
    job: dict[str, object] | None = None
    message: str | None = None
    if ingest:
        try:
            job = job_to_dict(services.jobs.start())
        except JobRunningError:
            message = BUSY
    return {
        "source": source,
        "title": page.title,
        "url": page.url,
        "chars": len(page.text),
        "job": job,
        "message": message,
    }


@router.post("/api/web")
def api_web(body: WebRequest, services: ServicesDep) -> dict[str, object]:
    """Añade una página web; 422 si la URL no es válida, 502 si no se puede descargar."""
    try:
        return add_web_page(services, body.url, body.ingest)
    except InvalidURLError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    except WebFetchError as e:
        raise HTTPException(status_code=502, detail=str(e)) from None


@router.post("/ui/web", response_class=HTMLResponse)
def ui_web(request: Request, services: ServicesDep, url: Annotated[str, Form()]) -> HTMLResponse:
    """Igual que /api/web, pero devuelve el fragmento _upload.html (también con error)."""
    try:
        result = add_web_page(services, url, ingest=True)
    except WebFetchError as e:
        context: dict[str, object] = {
            "saved": [],
            "skipped": [{"name": url, "reason": str(e)}],
            "job": None,
            "message": None,
        }
        return TEMPLATES.TemplateResponse(request, "_upload.html", context)
    context = {
        "saved": [result["source"]],
        "skipped": [],
        "job": result["job"],
        "message": result["message"],
    }
    if result["job"] is not None:
        services.last_upload = context
    return TEMPLATES.TemplateResponse(request, "_upload.html", context)
