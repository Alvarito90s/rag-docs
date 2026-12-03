"""Answerer: búsqueda + contexto + streaming LLM + resolución de citas."""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from docuchat.config import Settings
from docuchat.generation.citations import Source, is_no_answer, resolve_citations
from docuchat.generation.condense import Condenser, Turn
from docuchat.generation.llm_client import ChatModel, make_chat_model
from docuchat.generation.pinned import load_pinned
from docuchat.generation.prompts import NO_ANSWER, build_context, build_messages
from docuchat.models import SearchResult
from docuchat.retrieval.searcher import build_searcher


class Retriever(Protocol):
    """Cualquier cosa que busque chunks (Searcher cumple este protocolo)."""

    def search(self, query: str, top_k: int) -> list[SearchResult]: ...


@dataclass(frozen=True)
class Answer:
    """Respuesta final con sus fuentes."""

    question: str
    text: str
    sources: list[Source]
    invalid_citations: list[int]
    no_answer: bool
    context: list[SearchResult]
    notes: list[str] = field(default_factory=list)  # avisos (documentos anclados)
    query: str = ""  # pregunta usada para buscar y responder (la reescrita, si la hay)


class Answerer:
    """Responde preguntas con RAG: retrieve → stream → finalize."""

    def __init__(
        self,
        retriever: Retriever,
        chat: ChatModel,
        *,
        top_k: int,
        context_max_chars: int,
        documents_dir: Path | None = None,
        pinned_max_chars: int = 24000,
        condenser: Condenser | None = None,
    ) -> None:
        self._retriever = retriever
        self._chat = chat
        self._top_k = top_k
        self._context_max_chars = context_max_chars
        self._documents_dir = documents_dir
        self._pinned_max_chars = pinned_max_chars
        self._condenser = condenser

    def standalone(self, question: str, history: Sequence[Turn]) -> str:
        """La pregunta reescrita con el historial; la misma si no hay condenser o historial."""
        if self._condenser is None or not history:
            return question
        return self._condenser.condense(history, question)

    def retrieve(self, question: str) -> list[SearchResult]:
        """Busca top_k chunks y devuelve los que caben en el contexto."""
        results = self._retriever.search(question, self._top_k)
        _, used = build_context(results, self._context_max_chars)
        return used

    def retrieve_pinned(
        self, question: str, pinned: Sequence[str]
    ) -> tuple[list[SearchResult], list[str]]:
        """Contexto con los documentos anclados que caben; si no cabe ninguno, búsqueda normal."""
        if not pinned:
            return self.retrieve(question), []
        if self._documents_dir is None:
            notes = ["No hay carpeta de documentos: se usa la búsqueda normal."]
            return self.retrieve(question), notes
        loaded = load_pinned(self._documents_dir, pinned, self._pinned_max_chars)
        if loaded.results:
            return loaded.results, loaded.notes
        return self.retrieve(question), [*loaded.notes, "Se usa la búsqueda normal."]

    def stream(self, question: str, context: Sequence[SearchResult]) -> Iterator[str]:
        """Trozos de la respuesta del LLM; NO_ANSWER sin llamar al LLM si no hay contexto."""
        if not context:
            yield NO_ANSWER
            return
        # retrieve ya recorta la búsqueda normal; el tope mayor solo afecta a los anclados
        limit = max(self._context_max_chars, self._pinned_max_chars)
        texto, _ = build_context(context, limit)
        yield from self._chat.stream(build_messages(question, texto))

    def finalize(
        self,
        question: str,
        text: str,
        context: Sequence[SearchResult],
        notes: Sequence[str] = (),
        query: str | None = None,
    ) -> Answer:
        """Construye el Answer a partir del texto completo."""
        limpio = text.strip()
        if not limpio:
            limpio = NO_ANSWER
        no = is_no_answer(limpio)
        if no:
            sources: list[Source] = []
            invalid: list[int] = []
        else:
            sources, invalid = resolve_citations(limpio, context)
        return Answer(
            question=question,
            text=limpio,
            sources=sources,
            invalid_citations=invalid,
            no_answer=no,
            context=list(context),
            notes=list(notes),
            query=query if query is not None else question,
        )

    def ask(
        self,
        question: str,
        on_token: Callable[[str], None] | None = None,
        pinned: Sequence[str] = (),
        history: Sequence[Turn] = (),
    ) -> Answer:
        """standalone + retrieve_pinned + stream (on_token por trozo) + finalize."""
        query = self.standalone(question, history)
        context, notes = self.retrieve_pinned(query, pinned)
        pieces: list[str] = []
        for piece in self.stream(query, context):
            pieces.append(piece)
            if on_token is not None:
                on_token(piece)
        return self.finalize(question, "".join(pieces), context, notes, query=query)


def build_answerer(
    settings: Settings,
    *,
    retriever: Retriever | None = None,
    chat: ChatModel | None = None,
    top_k: int | None = None,
) -> Answerer:
    """Answerer con build_searcher, make_chat_model y los parámetros de settings."""
    chat_model = chat or make_chat_model(settings)
    condenser = (
        Condenser(
            chat_model,
            max_turns=settings.conversation_max_turns,
            max_chars=settings.condense_max_chars,
        )
        if settings.conversation_enabled
        else None
    )
    return Answerer(
        retriever or build_searcher(settings),
        chat_model,
        top_k=top_k if top_k is not None else settings.top_k,
        context_max_chars=settings.context_max_chars,
        documents_dir=settings.documents_dir,
        pinned_max_chars=settings.pinned_max_chars,
        condenser=condenser,
    )
