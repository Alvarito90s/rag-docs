"""Tests de la spec 161: conversaciones guardadas en la API y la web."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from docuchat.api.app import create_app
from docuchat.config import Settings
from docuchat.generation.prompts import NO_ANSWER
from tests.api.conftest import FakeChat
from tests.api.test_conversation_api import events_of

PROJECT = Path(__file__).resolve().parents[2]
ASSETS_161 = PROJECT / "tasks" / "assets" / "200"  # el rediseño 200 sustituye a la 161
DESTINOS_161 = {
    "index.html": PROJECT / "src" / "docuchat" / "api" / "templates" / "index.html",
    "app.js": PROJECT / "src" / "docuchat" / "api" / "static" / "app.js",
    "style.css": PROJECT / "src" / "docuchat" / "api" / "static" / "style.css",
}


@pytest.fixture()
def conv_chat() -> FakeChat:
    return FakeChat()


@pytest.fixture()
def saved_client(
    api_settings: Settings, embedder: object, conv_chat: FakeChat
) -> Iterator[TestClient]:
    app = create_app(
        api_settings.model_copy(update={"conversation_enabled": True}),
        embedder=embedder,  # type: ignore[arg-type]
        chat=conv_chat,
    )
    services = app.state.services
    services.jobs.start()
    services.jobs.wait(services.jobs.latest().id)
    yield TestClient(app)


def done_of(client: TestClient, body: dict[str, object]) -> dict[str, object]:
    event, data = events_of(client.post("/api/ask", json=body).text)[-1]
    assert event == "done"
    return data


def test_ask_guarda(saved_client: TestClient) -> None:
    first = done_of(saved_client, {"question": "¿Precio?"})
    cid = first["conversation_id"]
    assert isinstance(cid, str)
    history = [{"question": "¿Precio?", "answer": first["text"]}]
    second = done_of(
        saved_client, {"question": "¿Y el plazo?", "history": history, "conversation_id": cid}
    )
    assert second["conversation_id"] == cid
    conv = saved_client.get(f"/api/conversations/{cid}").json()
    assert [t["question"] for t in conv["turns"]] == ["¿Precio?", "¿Y el plazo?"]


def test_listado(saved_client: TestClient) -> None:
    done_of(saved_client, {"question": "¿Precio?"})
    listed = saved_client.get("/api/conversations").json()
    assert len(listed) == 1
    assert set(listed[0]) == {"id", "title", "created_at", "updated_at", "turns"}
    assert listed[0]["turns"] == 1
    assert listed[0]["title"] == "¿Precio?"


def test_borrar(saved_client: TestClient) -> None:
    cid = done_of(saved_client, {"question": "¿Precio?"})["conversation_id"]
    assert saved_client.delete(f"/api/conversations/{cid}").status_code == 204
    assert saved_client.get(f"/api/conversations/{cid}").status_code == 404
    assert saved_client.delete("/api/conversations/desconocido").status_code == 404


def test_no_answer_no_guarda(saved_client: TestClient, conv_chat: FakeChat) -> None:
    conv_chat.pieces = [NO_ANSWER]
    assert done_of(saved_client, {"question": "¿Precio?"})["conversation_id"] is None
    assert saved_client.get("/api/conversations").json() == []


def test_flag_apagado(ingested: TestClient, api_settings: Settings) -> None:
    assert done_of(ingested, {"question": "¿Precio?"})["conversation_id"] is None
    assert ingested.get("/api/conversations").status_code == 404
    assert not api_settings.conversations_path.exists()


def test_index_saved(saved_client: TestClient) -> None:
    page = saved_client.get("/").text
    assert 'id="saved"' in page
    assert 'id="saved-list"' in page


def test_copias_exactas_161() -> None:
    for nombre, destino in DESTINOS_161.items():
        assert (ASSETS_161 / nombre).read_bytes() == destino.read_bytes(), (
            f"{nombre} difiere de tasks/assets/182/"
        )


def test_conversations_path(api_settings: Settings) -> None:
    assert api_settings.conversations_path == api_settings.data_dir / "conversations.sqlite3"
    assert api_settings.conversations_list_max == 50
