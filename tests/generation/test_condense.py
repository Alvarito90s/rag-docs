"""Tests de la spec 160: reescritura de la pregunta con el historial."""

from collections.abc import Iterator, Sequence

import pytest

from docuchat.config import Settings
from docuchat.generation.answer import Answerer, build_answerer
from docuchat.generation.condense import (
    Condenser,
    Turn,
    build_condense_messages,
    clean_condensed,
)
from docuchat.models import Chunk, SearchResult, make_chunk_id


class FakeChat:
    """Devuelve una respuesta por llamada, en orden (la última se repite)."""

    def __init__(self, *responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[list[object]] = []

    def stream(self, messages: Sequence[object]) -> Iterator[str]:
        self.calls.append(list(messages))
        index = min(len(self.calls), len(self.responses)) - 1
        yield from self.responses[index]


class FakeRetriever:
    def __init__(self) -> None:
        self.queries: list[str] = []
        chunk = Chunk(
            chunk_id=make_chunk_id("a.md", 1, 0),
            source="a.md",
            doc_sha256="a" * 64,
            page=1,
            position=0,
            text="Texto.",
        )
        self.results = [SearchResult(chunk=chunk, rank=1, score=0.1)]

    def search(self, query: str, top_k: int) -> list[SearchResult]:
        self.queries.append(query)
        return self.results


def make(chat: FakeChat, retriever: FakeRetriever, condenser: Condenser | None) -> Answerer:
    return Answerer(retriever, chat, top_k=5, context_max_chars=6000, condenser=condenser)


def test_mensajes() -> None:
    history = [Turn(f"Pregunta {i}", f"Respuesta {i} [1] y [2, 3].") for i in range(1, 7)]
    user = str(build_condense_messages(history, "¿y el K2?", 4)[1]["content"])
    for i in (3, 4, 5, 6):
        assert f"Usuario: Pregunta {i}" in user
    assert "Pregunta 1\n" not in user and "Pregunta 2\n" not in user
    assert "[1]" not in user and "[2, 3]" not in user
    assert user.endswith("Última pregunta: ¿y el K2?\n\nPregunta reescrita:")


@pytest.mark.parametrize(
    ("text", "max_chars", "expected"),
    [
        ("Pregunta reescrita: «¿Qué precio tiene?»", 400, "¿Qué precio tiene?"),
        ('\n  "¿Hola?"\nexplicación', 400, "¿Hola?"),
        ("", 400, "FALLBACK"),
        ("x" * 500, 400, "FALLBACK"),
    ],
)
def test_clean(text: str, max_chars: int, expected: str) -> None:
    assert clean_condensed(text, "FALLBACK", max_chars) == expected


def test_sin_historial_no_llama() -> None:
    chat = FakeChat(["no"])
    assert Condenser(chat, max_turns=4, max_chars=400).condense([], "q") == "q"
    assert chat.calls == []


def test_con_historial() -> None:
    chat = FakeChat(["«¿Cada cuántos usos se limpia ", "el filtro del Termia K2?»"])
    result = Condenser(chat, max_turns=4, max_chars=400).condense([Turn("a", "b")], "¿y el K2?")
    assert result == "¿Cada cuántos usos se limpia el filtro del Termia K2?"


def test_answerer_reescribe() -> None:
    chat = FakeChat(["P2"], ["Dato [1]."])
    retriever = FakeRetriever()
    condenser = Condenser(chat, max_turns=4, max_chars=400)
    answer = make(chat, retriever, condenser).ask(
        "¿y el K2?", history=[Turn("¿Filtro K1?", "Cada 120 usos [1].")]
    )
    assert retriever.queries == ["P2"]
    assert "Pregunta: P2" in str(chat.calls[1])
    assert answer.question == "¿y el K2?"
    assert answer.query == "P2"


def test_answerer_sin_condenser() -> None:
    chat = FakeChat(["Dato [1]."])
    retriever = FakeRetriever()
    answer = make(chat, retriever, None).ask("¿y el K2?", history=[Turn("a", "b")])
    assert retriever.queries == ["¿y el K2?"]
    assert len(chat.calls) == 1
    assert answer.query == "¿y el K2?"


def test_build_answerer_flag(settings: Settings) -> None:
    chat, retriever = FakeChat(["x"]), FakeRetriever()
    off = build_answerer(settings, retriever=retriever, chat=chat)
    assert off._condenser is None  # noqa: SLF001
    on = build_answerer(
        settings.model_copy(update={"conversation_enabled": True}), retriever=retriever, chat=chat
    )
    assert isinstance(on._condenser, Condenser)  # noqa: SLF001


def test_defaults(settings: Settings) -> None:
    assert settings.conversation_enabled is False
    assert settings.conversation_max_turns == 4
    assert settings.condense_max_chars == 400
