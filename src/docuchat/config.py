from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración de DocuChat; cada campo se sobreescribe con DOCUCHAT_<NOMBRE>."""

    model_config = SettingsConfigDict(
        env_prefix="DOCUCHAT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Servidor LLM (oMLX local, API compatible con OpenAI)
    llm_base_url: str = "http://127.0.0.1:8000/v1"
    llm_api_key: str = ""  # secreto: se pone en .env, nunca en el código
    llm_model: str = "Qwen3.6-35B-A3B-6bit"
    # Embeddings (mismo servidor y misma clave por defecto)
    embedding_base_url: str = "http://127.0.0.1:8000/v1"
    embedding_model: str = "Qwen3-Embedding-0.6B-4bit-DWQ"
    request_timeout: float = Field(default=60.0, gt=0)
    # Rutas
    documents_dir: Path = Path("samples")
    data_dir: Path = Path("data")
    # Chunking
    chunk_size: int = Field(default=800, gt=0)
    chunk_overlap: int = Field(default=120, ge=0)
    # Indexado
    embedding_batch_size: int = Field(default=32, gt=0)
    request_max_retries: int = Field(default=3, ge=0)
    chroma_collection: str = "chunks"
    # Búsqueda
    top_k: int = Field(default=5, gt=0)  # resultados que se devuelven
    candidate_k: int = Field(default=20, gt=0)  # candidatos por buscador antes de fusionar
    rrf_k: int = Field(default=60, gt=0)
    query_instruction: str = "Given a question, retrieve passages that answer the question"
    # Reranker (oMLX /v1/rerank; activado por defecto, decisión H3)
    rerank_enabled: bool = True
    rerank_base_url: str = "http://127.0.0.1:8000/v1"
    rerank_model: str = "Qwen3-Reranker-0.6B-4bit"
    rerank_candidates: int = Field(default=10, gt=0)  # candidatos de RRF que se reordenan
    rerank_instruction: str = "Given a question, retrieve passages that answer the question"
    # Retrieval contextual (fase 11): metadatos por defecto; LLM opcional
    contextual_meta_enabled: bool = True  # "Documento «fuente». Primera frase."
    contextual_meta_head_chars: int = Field(default=400, gt=0)  # dónde buscar la primera frase
    contextual_meta_max_chars: int = Field(default=200, gt=0)  # recorte de la primera frase
    contextual_enabled: bool = False
    contextual_model: str = ""  # vacío = llm_model
    contextual_head_chars: int = Field(default=1500, gt=0)  # principio del documento
    contextual_window_chars: int = Field(default=3000, gt=0)  # página del chunk
    contextual_max_chars: int = Field(default=300, gt=0)  # recorte del contexto generado
    contextual_max_tokens: int = Field(default=200, gt=0)
    # Generación
    llm_max_tokens: int = Field(default=1024, gt=0)
    llm_temperature: float = Field(default=0.0, ge=0, le=2)
    llm_thinking: bool = False  # razonamiento de Qwen (más lento); se pasa como enable_thinking
    context_max_chars: int = Field(default=6000, gt=0)  # tope del contexto que se manda al LLM
    pinned_max_chars: int = Field(default=24000, gt=0)  # tope con documentos anclados
    conversation_enabled: bool = False  # reescribe la pregunta con el historial (spec 160)
    conversation_max_turns: int = Field(default=4, gt=0)  # turnos que ve la reescritura
    condense_max_chars: int = Field(default=400, gt=0)  # reescritura más larga → se descarta
    conversations_list_max: int = Field(default=50, gt=0)  # conversaciones que lista la API
    # API web
    upload_max_mb: int = Field(default=50, gt=0)  # tamaño máximo por archivo subido (spec 180)
    watch_enabled: bool = False  # ingesta automática al cambiar documents_dir (spec 181)
    watch_interval: float = Field(default=5.0, gt=0)  # segundos entre comprobaciones
    web_max_mb: int = Field(default=5, gt=0)  # tamaño máximo de una página web (spec 190)
    web_user_agent: str = "DocuChat-Local/1.2"
    web_dir: str = "web"  # subcarpeta de documents_dir para las páginas web
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8001, gt=0, le=65535)  # 8000 lo usa oMLX

    @model_validator(mode="after")
    def _check_search(self) -> "Settings":
        """Rechaza candidate_k menor que top_k."""
        if self.candidate_k < self.top_k:
            raise ValueError("candidate_k debe ser mayor o igual que top_k")
        return self

    @model_validator(mode="after")
    def _check_rerank(self) -> "Settings":
        """Rechaza rerank_candidates menor que top_k."""
        if self.rerank_candidates < self.top_k:
            raise ValueError("rerank_candidates debe ser mayor o igual que top_k")
        return self

    @property
    def chroma_dir(self) -> Path:
        """Carpeta de la base vectorial."""
        return self.data_dir / "chroma"

    @property
    def fts_path(self) -> Path:
        """Archivo SQLite del índice léxico (FTS5)."""
        return self.data_dir / "fts.sqlite3"

    @property
    def context_cache_path(self) -> Path:
        """Caché SQLite de contextos generados (reset_index no la borra)."""
        return self.data_dir / "context_cache.sqlite3"

    @property
    def conversations_path(self) -> Path:
        """Archivo SQLite de las conversaciones guardadas (spec 161)."""
        return self.data_dir / "conversations.sqlite3"

    @property
    def registry_path(self) -> Path:
        """Archivo SQLite del registro de documentos indexados."""
        return self.data_dir / "registry.sqlite3"

    @model_validator(mode="after")
    def _check_chunking(self) -> "Settings":
        """Rechaza un solape mayor o igual que el tamaño de chunk."""
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap debe ser menor que chunk_size")
        return self


@lru_cache
def get_settings() -> Settings:
    """Devuelve una instancia única (cacheada) de Settings."""
    return Settings()
