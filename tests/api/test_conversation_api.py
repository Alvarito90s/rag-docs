"""Tests de la spec 160: historial en /api/ask y en la web."""

import json
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from docuchat.api.app import create_app
from docuchat.config import Settings

PROJECT = Path(__file__).resolve().parents[2]
ASSETS_160 = PROJECT / "tasks" / "assets" / "200"  # el rediseño 200 sustituye a las anteriores
DESTINOS_160 = {
    "index.html": PROJECT / "src" / "docuchat" / "api" / "templates" / "index.html",
    "app.js": PROJECT / "src" / "docuchat" / "api" / "static" / "app.js",
    "style.css": PROJECT / "src" / "docuchat" / "api" / "static" / "style.css",
}
HISTORY = [{"question": "¿Precio del contrato?", "answer": "4.800 euros [1]."}]


class SeqChat:
    """Una respuesta por llamada, en orden (la última se repite)."""

    def __init__(self, *responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[list[object]] = []

    def stream(self, messages: Sequence[object]) -> Iterator[str]:
        self.calls.append(list(messages))
        yield from self.responses[min(len(self.calls), len(self.responses)) - 1]


def events_of(body: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in body.strip().split("\n\n"):
        event, data = "message", ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event = line[len("event: ") :]
            elif line.startswith("data: "):
                data += line[len("data: ") :]
        events.append((event, json.loads(data)))
    return events


@pytest.fixture()
def conv_client(api_settings: Settings, embedder: object) -> Iterator[TestClient]:
    chat = SeqChat(["Pregunta autónoma"], ["Dato ", "[1]."])
    app = create_app(
        api_settings.model_copy(update={"conversation_enabled": True}),
        embedder=embedder,  # type: ignore[arg-type]
        chat=chat,
    )
    services = app.state.services
    services.jobs.start()
    services.jobs.wait(services.jobs.latest().id)
    yield TestClient(app)


def test_query_event(conv_client: TestClient) -> None:
    resp = conv_client.post("/api/ask", json={"question": "¿y la garantía?", "history": HISTORY})
    events = events_of(resp.text)
    assert events[0] == ("query", {"text": "Pregunta autónoma"})
    assert all(event == "token" for event, _ in events[1:-1])
    assert events[-1][0] == "done"
    assert events[-1][1]["query"] == "Pregunta autónoma"


def test_flag_apagado_ignora_historial(ingested: TestClient, chat: Any) -> None:
    events = events_of(
        ingested.post("/api/ask", json={"question": "pregunta", "history": HISTORY}).text
    )
    assert "query" not in [event for event, _ in events]
    assert len(chat.calls) == 1
    assert events[-1][1]["query"] == "pregunta"


def test_historial_maximo(client: TestClient) -> None:
    history = [{"question": "q", "answer": "a"}] * 21
    assert client.post("/api/ask", json={"question": "q", "history": history}).status_code == 422


def test_index_data_conversation(client: TestClient, conv_client: TestClient) -> None:
    normal, conv = client.get("/").text, conv_client.get("/").text
    assert 'data-conversation="0"' in normal
    assert 'data-conversation="1"' in conv
    for page in (normal, conv):
        assert 'id="thread"' in page
        assert 'id="new-conversation"' in page


def test_copias_exactas_160() -> None:
    for nombre, destino in DESTINOS_160.items():
        assert (ASSETS_160 / nombre).read_bytes() == destino.read_bytes(), (
            f"{nombre} difiere de tasks/assets/182/"
        )
