"""Rutas web: servir archivos de documentos con /files/{source}."""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.responses import Response

from docuchat.api.app import ServicesDep
from docuchat.api.jobs import JobRunningError, job_to_dict
from docuchat.api.routes_api import documents as list_documents
from docuchat.api.routes_api import file_url, indexed_url
from docuchat.api.uploads import accept_attribute
from docuchat.index.vector_store import VectorStore
from docuchat.ingest.scanner import is_supported

router = APIRouter()

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")
STATIC_DIR = Path(__file__).parent / "static"


def static_url(path: str) -> str:
    """'/static/<path>?v=<mtime>': cambia con el archivo, así no se mezclan versiones."""
    file = STATIC_DIR / path
    version = file.stat().st_mtime_ns if file.is_file() else 0
    return f"/static/{path}?v={version}"


TEMPLATES.env.globals["static_url"] = static_url


@router.get("/", response_class=HTMLResponse)
def index(request: Request, services: ServicesDep) -> HTMLResponse:
    """Página de preguntas."""
    return TEMPLATES.TemplateResponse(
        request,
        "index.html",
        {
            "chunks": services.searcher.size(),
            "llm_model": services.settings.llm_model,
            "documents": [str(d["source"]) for d in list_documents(services)],
            "conversation_enabled": services.settings.conversation_enabled,
        },
    )


def resolve_document(root: Path, source: str) -> Path | None:
    """Ruta del documento source dentro de root, o None si sale de root."""
    base = root.resolve()
    path = (base / source).resolve()
    if not path.is_relative_to(base):
        return None
    if not path.is_file():
        return None
    if not is_supported(path):
        return None
    return path


@router.get("/files/{source:path}")
def get_file(source: str, services: ServicesDep) -> FileResponse:
    """Sirve el archivo de documento original; 404 si no existe o no es soportado."""
    path = resolve_document(services.settings.documents_dir, source)
    if path is None:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return FileResponse(path)


@router.get("/indexed/{source:path}", response_class=HTMLResponse)
def indexed_page(request: Request, source: str, services: ServicesDep) -> HTMLResponse:
    """Texto indexado de un documento (fragmentos con su contexto); 404 si no está."""
    settings = services.settings
    store = VectorStore(settings.chroma_dir, settings.chroma_collection, settings.embedding_model)
    chunks = store.chunks_for_source(source)
    if not chunks:
        raise HTTPException(status_code=404, detail="Documento no indexado")
    return TEMPLATES.TemplateResponse(
        request,
        "indexed.html",
        {"source": source, "chunks": chunks, "url": file_url(source)},
    )


@router.get("/documents", response_class=HTMLResponse)
def documents_page(request: Request, services: ServicesDep) -> HTMLResponse:
    """Página con la lista de documentos indexados y botones de ingesta."""
    last = services.jobs.latest()
    job = job_to_dict(last) if last is not None else None
    upload, services.last_upload = services.last_upload, None
    return TEMPLATES.TemplateResponse(
        request,
        "documents.html",
        {
            "documents": [
                {**d, "indexed_url": indexed_url(str(d["source"]))}
                for d in list_documents(services)
            ],
            "job": job,
            "message": None,
            "documents_dir": str(services.settings.documents_dir),
            "accept": accept_attribute(),
            "upload": upload,
        },
    )


@router.post("/ui/ingest", response_class=HTMLResponse)
def ui_start_ingest(
    request: Request,
    services: ServicesDep,
    reset: bool = Query(default=False),
) -> HTMLResponse:
    """Lanza una ingesta desde la UI y devuelve el fragmento de progreso."""
    try:
        job = services.jobs.start(reset)
    except JobRunningError:
        return TEMPLATES.TemplateResponse(
            request,
            "_job.html",
            {"job": None, "message": "Ya hay una ingesta en marcha"},
        )
    return TEMPLATES.TemplateResponse(
        request,
        "_job.html",
        {"job": job_to_dict(job), "message": None},
    )


@router.get("/ui/ingest/{job_id}", response_class=HTMLResponse)
def ui_ingest_status(request: Request, job_id: str, services: ServicesDep) -> Response:
    """Devuelve el fragmento de progreso de una ingesta por su ID."""
    job = services.jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Ingesta no encontrada")
    headers: dict[str, str] = {}
    if job.status != "running":
        headers["HX-Refresh"] = "true"
    return TEMPLATES.TemplateResponse(
        request,
        "_job.html",
        {"job": job_to_dict(job), "message": None},
        background=None,
        headers=headers,
    )
