"""Tests de la spec 150: documentos anclados."""

import shutil
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from docuchat.config import Settings
from docuchat.generation.answer import Answerer
from docuchat.generation.citations import Source
from docuchat.generation.pinned import context_chars, load_pinned, page_results
from docuchat.ingest.scanner import load_document
from docuchat.models import Chunk, SearchResult, make_chunk_id

SAMPLES = Path(__file__).resolve().parents[2] / "samples"
CONTRATO = "contrato_servicios.pdf"


@pytest.fixture()
def docs(tmp_path: Path) -> Path:
    d = tmp_path / "docs"
    shutil.copytree(SAMPLES, d)
    (tmp_path / "fuera.txt").write_text("secreto")
    return d


class FakeRetriever:
    def __init__(self) -> None:
        self.calls = 0
        chunk = Chunk(
            chunk_id=make_chunk_id("otro.md", 1, 0),
            source="otro.md",
            doc_sha256="a" * 64,
            page=1,
            position=0,
            text="Texto de la búsqueda normal.",
        )
        self.results = [SearchResult(chunk=chunk, rank=1, score=0.1)]

    def search(self, query: str, top_k: int) -> list[SearchResult]:
        self.calls += 1
        return self.results


class FakeChat:
    def __init__(self, pieces: list[str]) -> None:
        self.pieces = pieces
        self.calls: list[list[object]] = []

    def stream(self, messages: Sequence[object]) -> Iterator[str]:
        self.calls.append(list(messages))
        yield from self.pieces


def make(
    retriever: FakeRetriever,
    chat: FakeChat,
    docs: Path | None,
    *,
    pinned_max_chars: int = 24000,
) -> Answerer:
    return Answerer(
        retriever,
        chat,
        top_k=5,
        context_max_chars=500,
        documents_dir=docs,
        pinned_max_chars=pinned_max_chars,
    )


def test_carga_por_paginas(docs: Path) -> None:
    loaded = load_pinned(docs, [CONTRATO], 24000)
    doc = load_document(docs / CONTRATO, docs)
    assert [r.chunk.page for r in loaded.results] == [1, 2, 3, 4]
    assert [r.chunk.text for r in loaded.results] == [p.text for p in doc.pages]
    assert [r.rank for r in loaded.results] == [1, 2, 3, 4]
    assert loaded.notes == []


def test_no_cabe(docs: Path) -> None:
    loaded = load_pinned(docs, [CONTRATO], 100)
    assert loaded.results == []
    assert len(loaded.notes) == 1
    assert "no cabe entero" in loaded.notes[0]


def test_no_encontrado(docs: Path) -> None:
    loaded = load_pinned(docs, ["nope.pdf", "../fuera.txt"], 24000)
    assert loaded.results == []
    assert len(loaded.notes) == 2
    assert all("no se encuentra" in n for n in loaded.notes)


def test_acumulado(docs: Path) -> None:
    exacto = context_chars(page_results(docs / CONTRATO, docs))
    loaded = load_pinned(docs, [CONTRATO, "manual_cafetera.pdf"], exacto)
    assert {r.chunk.source for r in loaded.results} == {CONTRATO}
    assert len(loaded.notes) == 1
    assert loaded.notes[0].startswith("«manual_cafetera.pdf» no cabe entero")


def test_sin_repetir(docs: Path) -> None:
    assert len(load_pinned(docs, [CONTRATO, CONTRATO], 24000).results) == 4


def test_answerer_anclado(docs: Path) -> None:
    retriever = FakeRetriever()
    chat = FakeChat(["Dato [2]."])
    answer = make(retriever, chat, docs).ask("q", pinned=[CONTRATO])
    assert retriever.calls == 0
    assert "[3] contrato_servicios.pdf, p. 3" in str(chat.calls[0])
    assert answer.sources == [Source(2, CONTRATO, 2)]
    assert answer.notes == []


def test_answerer_no_cabe(docs: Path) -> None:
    retriever = FakeRetriever()
    answer = make(retriever, FakeChat(["Dato [1]."]), docs, pinned_max_chars=100).ask(
        "q", pinned=[CONTRATO]
    )
    assert retriever.calls == 1
    assert answer.notes[-1] == "Se usa la búsqueda normal."
    assert answer.sources == [Source(1, "otro.md", 1)]


def test_answerer_sin_carpeta() -> None:
    retriever = FakeRetriever()
    context, notes = make(retriever, FakeChat([]), None).retrieve_pinned("q", ["x"])
    assert context == retriever.results
    assert notes == ["No hay carpeta de documentos: se usa la búsqueda normal."]


def test_sin_anclar_igual(docs: Path) -> None:
    answerer = make(FakeRetriever(), FakeChat([]), docs)
    assert answerer.retrieve_pinned("q", ()) == (answerer.retrieve("q"), [])


def test_defaults(settings: Settings) -> None:
    assert settings.pinned_max_chars == 24000
