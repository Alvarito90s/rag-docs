"""Rutas de subida: POST /api/upload (JSON) y POST /ui/upload (fragmento HTMX)."""

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse

from docuchat.api.app import Services, ServicesDep
from docuchat.api.jobs import JobRunningError, job_to_dict
from docuchat.api.routes_web import TEMPLATES
from docuchat.api.uploads import store_files

router = APIRouter()

BUSY = "Ya hay una ingesta en marcha: pulsa Actualizar índice cuando termine"

FilesField = Annotated[list[UploadFile], File()]
OverwriteField = Annotated[bool, Form()]
IngestField = Annotated[bool, Form()]


def handle_upload(
    services: Services, files: list[UploadFile], overwrite: bool, ingest: bool
) -> dict[str, object]:
    """Guarda los archivos y, si se pide y hay alguno nuevo, lanza la ingesta."""
    settings = services.settings
    outcome = store_files(
        settings.documents_dir,
        [(f.filename, f.file) for f in files],
        overwrite=overwrite,
        max_bytes=settings.upload_max_mb * 1024 * 1024,
    )
    job: dict[str, object] | None = None
    message: str | None = None
    if ingest and outcome.saved:
        try:
            job = job_to_dict(services.jobs.start())
        except JobRunningError:
            message = BUSY
    return {
        "saved": outcome.saved,
        "skipped": [{"name": name, "reason": reason} for name, reason in outcome.skipped],
        "job": job,
        "message": message,
    }


@router.post("/api/upload")
def api_upload(
    services: ServicesDep,
    files: FilesField,
    overwrite: OverwriteField = False,
    ingest: IngestField = True,
) -> dict[str, object]:
    """Sube documentos a documents_dir y lanza la ingesta incremental."""
    return handle_upload(services, files, overwrite, ingest)


@router.post("/ui/upload", response_class=HTMLResponse)
def ui_upload(
    request: Request,
    services: ServicesDep,
    files: FilesField,
    overwrite: OverwriteField = False,
    ingest: IngestField = True,
) -> HTMLResponse:
    """Igual que /api/upload, pero devuelve el fragmento _upload.html."""
    result = handle_upload(services, files, overwrite, ingest)
    if result["job"] is not None:
        # al terminar la ingesta la página se recarga: /documents vuelve a mostrar el resultado
        services.last_upload = result
    return TEMPLATES.TemplateResponse(request, "_upload.html", result)
