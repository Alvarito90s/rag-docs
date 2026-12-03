"""App FastAPI con servicios compartidos (buscador, answerer, ingestas)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, cast

from fastapi import Depends, FastAPI, Request
from fastapi.staticfiles import StaticFiles

from docuchat import __version__
from docuchat.api.jobs import IngestJobs, JobRunningError
from docuchat.api.watcher import FolderWatcher
from docuchat.config import Settings, get_settings
from docuchat.generation.answer import build_answerer
from docuchat.generation.conversations import ConversationStore
from docuchat.generation.llm_client import ChatModel, make_chat_model
from docuchat.index.embeddings import Embedder
from docuchat.retrieval.searcher import build_searcher


class Services:
    """Objetos compartidos por todas las peticiones."""

    def __init__(
        self, settings: Settings, embedder: Embedder | None = None, chat: ChatModel | None = None
    ) -> None:
        self.settings = settings
        self.embedder = embedder
        self.chat = chat or make_chat_model(settings)
        self.conversations = (
            ConversationStore(settings.conversations_path)
            if settings.conversation_enabled
            else None
        )
        self.reload()
        self.jobs = IngestJobs(settings, embedder, self.reload)
        self.last_upload: dict[str, object] | None = None  # se muestra tras la recarga (180)
        self.watcher = (
            FolderWatcher(settings.documents_dir, settings.watch_interval, self.ingest_if_idle)
            if settings.watch_enabled
            else None
        )

    def ingest_if_idle(self) -> bool:
        """Lanza una ingesta incremental; False si ya hay una en marcha."""
        try:
            self.jobs.start()
        except JobRunningError:
            return False
        return True

    def reload(self) -> None:
        """Reconstruye searcher y answerer (tras cada ingesta)."""
        self.searcher = build_searcher(settings=self.settings, embedder=self.embedder)
        self.answerer = build_answerer(
            settings=self.settings,
            retriever=self.searcher,
            chat=self.chat,
        )


def get_services(request: Request) -> Services:
    """Dependencia FastAPI: los servicios guardados en app.state."""
    return cast(Services, request.app.state.services)


ServicesDep = Annotated[Services, Depends(get_services)]


def create_app(
    settings: Settings | None = None,
    *,
    embedder: Embedder | None = None,
    chat: ChatModel | None = None,
) -> FastAPI:
    """App DocuChat; embedder y chat inyectables para tests."""
    settings = settings or get_settings()

    services = Services(settings, embedder, chat)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Arranca y para la carpeta vigilada con la app (spec 181)."""
        if services.watcher is not None:
            services.watcher.start()
        try:
            yield
        finally:
            if services.watcher is not None:
                services.watcher.stop()

    app = FastAPI(title="DocuChat Local", version=__version__, lifespan=lifespan)
    app.state.services = services
    from docuchat.api.routes_api import router
    from docuchat.api.routes_conversations import router as conversations_router
    from docuchat.api.routes_upload import router as upload_router
    from docuchat.api.routes_web import router as web_router
    from docuchat.api.routes_web_pages import router as web_pages_router

    app.include_router(router)
    app.include_router(conversations_router)
    app.include_router(upload_router)
    app.include_router(web_pages_router)
    app.include_router(web_router)

    from docuchat.api.errors import install_html_404
    from docuchat.api.routes_web import TEMPLATES

    install_html_404(app, TEMPLATES)

    app.mount(
        "/static",
        StaticFiles(directory=Path(__file__).parent / "static"),
        name="static",
    )

    return app
