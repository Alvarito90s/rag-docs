"""Tests de la spec 141: VectorStore.chunks_for_source."""

from pathlib import Path

from docuchat.index.vector_store import VectorStore
from docuchat.models import Chunk, make_chunk_id


def mk(
    source: str, page: int, position: int, *, context: str = "", heading: str | None = None
) -> Chunk:
    return Chunk(
        chunk_id=make_chunk_id(source, page, position),
        source=source,
        doc_sha256="a" * 64,
        page=page,
        position=position,
        text=f"{source} p{page} c{position}",
        heading=heading,
        context=context,
    )


def store_with(tmp_path: Path, chunks: list[Chunk]) -> VectorStore:
    store = VectorStore(tmp_path / "chroma", "chunks", "fake")
    store.add(chunks, [[1.0, 0.0, float(i)] for i in range(len(chunks))])
    return store


def test_orden(tmp_path: Path) -> None:
    store = store_with(tmp_path, [mk("a.pdf", 2, 0), mk("a.pdf", 1, 1), mk("a.pdf", 1, 0)])
    assert [(c.page, c.position) for c in store.chunks_for_source("a.pdf")] == [
        (1, 0),
        (1, 1),
        (2, 0),
    ]


def test_solo_ese_documento_y_contexto(tmp_path: Path) -> None:
    store = store_with(
        tmp_path,
        [mk("a.pdf", 1, 0, context="Documento «a.pdf».", heading="Intro"), mk("b.md", 1, 0)],
    )
    chunks = store.chunks_for_source("a.pdf")
    assert [c.source for c in chunks] == ["a.pdf"]
    assert chunks[0].context == "Documento «a.pdf»."
    assert chunks[0].heading == "Intro"


def test_inexistente(tmp_path: Path) -> None:
    store = store_with(tmp_path, [mk("a.pdf", 1, 0)])
    assert store.chunks_for_source("nope.pdf") == []
    vacio = VectorStore(tmp_path / "vacio", "chunks", "fake")
    assert vacio.chunks_for_source("a.pdf") == []
