"""Tests de la spec 150: documentos anclados en la API y la web."""

import json
from pathlib import Path
from typing import Any

from starlette.testclient import TestClient

PROJECT = Path(__file__).resolve().parents[2]
ASSETS_150 = PROJECT / "tasks" / "assets" / "200"  # el rediseño 200 sustituye a las anteriores
DESTINOS_150 = {
    "index.html": PROJECT / "src" / "docuchat" / "api" / "templates" / "index.html",
    "app.js": PROJECT / "src" / "docuchat" / "api" / "static" / "app.js",
    "style.css": PROJECT / "src" / "docuchat" / "api" / "static" / "style.css",
}


def done_of(resp_text: str) -> dict[str, Any]:
    for block in resp_text.strip().split("\n\n"):
        event, data = "message", ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event = line[len("event: ") :]
            elif line.startswith("data: "):
                data += line[len("data: ") :]
        if event == "done":
            return dict(json.loads(data))
    raise AssertionError("sin evento done")


def test_ask_anclado(ingested: TestClient) -> None:
    resp = ingested.post("/api/ask", json={"question": "q", "pinned": ["contrato_servicios.pdf"]})
    done = done_of(resp.text)
    assert done["sources"][0]["source"] == "contrato_servicios.pdf"
    assert done["sources"][0]["page"] == 1
    assert done["notes"] == []


def test_ask_anclado_inexistente(ingested: TestClient) -> None:
    done = done_of(ingested.post("/api/ask", json={"question": "q", "pinned": ["nope.pdf"]}).text)
    assert any("no se encuentra" in n for n in done["notes"])
    assert done["notes"][-1] == "Se usa la búsqueda normal."


def test_ask_sin_anclar_notes_vacio(ingested: TestClient) -> None:
    assert done_of(ingested.post("/api/ask", json={"question": "q"}).text)["notes"] == []


def test_index_selector(ingested: TestClient) -> None:
    page = ingested.get("/").text
    assert 'id="pin"' in page
    assert 'value="contrato_servicios.pdf"' in page


def test_copias_exactas_150() -> None:
    for nombre, destino in DESTINOS_150.items():
        assert (ASSETS_150 / nombre).read_bytes() == destino.read_bytes(), (
            f"{nombre} difiere de tasks/assets/150/"
        )
