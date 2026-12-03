"""Tests de la spec 140: panel de evidencia."""

import json
from pathlib import Path
from typing import Any

from starlette.testclient import TestClient

from docuchat.api.app import Services
from docuchat.api.routes_api import answer_to_dict
from docuchat.generation.answer import Answer
from docuchat.generation.citations import Source
from docuchat.models import Chunk, SearchResult, make_chunk_id

PROJECT = Path(__file__).resolve().parents[2]
ASSETS_140 = PROJECT / "tasks" / "assets" / "200"  # el rediseño 200 sustituye a las anteriores
DESTINOS_140 = {
    "index.html": PROJECT / "src" / "docuchat" / "api" / "templates" / "index.html",
    "app.js": PROJECT / "src" / "docuchat" / "api" / "static" / "app.js",
    "style.css": PROJECT / "src" / "docuchat" / "api" / "static" / "style.css",
}


def parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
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


def mk(
    source: str,
    page: int,
    text: str,
    *,
    context: str = "",
    heading: str | None = None,
    rerank_score: float | None = None,
) -> SearchResult:
    chunk = Chunk(
        chunk_id=make_chunk_id(source, page, 0),
        source=source,
        doc_sha256="a" * 64,
        page=page,
        position=0,
        text=text,
        heading=heading,
        context=context,
    )
    return SearchResult(chunk=chunk, rank=1, score=0.1, rerank_score=rerank_score)


def answer_with(context: list[SearchResult], sources: list[Source]) -> Answer:
    return Answer(
        question="q",
        text="x",
        sources=sources,
        invalid_citations=[],
        no_answer=False,
        context=context,
    )


def test_done_incluye_fragmento(ingested: TestClient, services: Services) -> None:
    resp = ingested.post("/api/ask", json={"question": "pregunta"})
    done = [data for event, data in parse_sse(resp.text) if event == "done"][0]
    first = services.searcher.search("pregunta", 1)[0]
    s = done["sources"][0]
    assert s["text"] == first.chunk.text
    assert s["context"] == first.chunk.context
    assert s["heading"] == first.chunk.heading
    assert "rerank_score" in s


def test_answer_to_dict_usa_el_bloque_citado() -> None:
    context = [
        mk("a.pdf", 1, "Primero."),
        mk("b.pdf", 4, "Segundo fragmento.", context="Ctx", heading="H", rerank_score=0.9),
    ]
    data = answer_to_dict(answer_with(context, [Source(2, "b.pdf", 4)]))
    s = data["sources"][0]  # type: ignore[index]
    assert s["text"] == "Segundo fragmento."
    assert s["context"] == "Ctx"
    assert s["heading"] == "H"
    assert s["rerank_score"] == 0.9
    assert s["url"] == "/files/b.pdf#page=4"


def test_answer_to_dict_sin_rerank() -> None:
    data = answer_with([mk("a.pdf", 2, "Texto.")], [Source(1, "a.pdf", 2)])
    s = answer_to_dict(data)["sources"][0]  # type: ignore[index]
    assert s["rerank_score"] is None
    assert s["context"] == ""
    assert s["heading"] is None


def test_index_tiene_panel(client: TestClient) -> None:
    html = client.get("/").text
    for element_id in ("evidence", "evidence-text", "evidence-open", "evidence-close"):
        assert f'id="{element_id}"' in html
    for element_id in ("ask-form", "answer", "sources"):
        assert f'id="{element_id}"' in html


def test_app_js_panel(client: TestClient) -> None:
    js = client.get("/static/app.js").text
    assert "function showEvidence" in js
    assert "function highlight" in js
    assert "data-n" in js


def test_copias_exactas_140() -> None:
    for nombre, destino in DESTINOS_140.items():
        assert (ASSETS_140 / nombre).read_bytes() == destino.read_bytes(), (
            f"{nombre} difiere de tasks/assets/140/"
        )
