"""Tests de la spec 141: página de texto indexado."""

import html
from pathlib import Path
from urllib.parse import quote

import pytest
from starlette.testclient import TestClient

from docuchat.api.app import Services
from docuchat.index.contextualizer import make_meta_contextualizer
from docuchat.index.vector_store import VectorStore

PROJECT = Path(__file__).resolve().parents[2]
TEMPLATES = PROJECT / "src" / "docuchat" / "api" / "templates"
STATIC = PROJECT / "src" / "docuchat" / "api" / "static"
ASSETS = PROJECT / "tasks" / "assets"


def first_chunk_text(services: Services, source: str) -> str:
    s = services.settings
    store = VectorStore(s.chroma_dir, s.chroma_collection, s.embedding_model)
    return store.chunks_for_source(source)[0].text


def test_pagina_indexada(ingested: TestClient, services: Services) -> None:
    resp = ingested.get("/indexed/contrato_servicios.pdf")
    assert resp.status_code == 200
    page = resp.text
    assert "contrato_servicios.pdf" in page
    assert "fragmentos indexados" in page
    assert "p. 1 · fragmento 1" in page
    assert html.escape(first_chunk_text(services, "contrato_servicios.pdf")) in page


def test_contexto_visible(
    client: TestClient, services: Services, monkeypatch: pytest.MonkeyPatch
) -> None:
    # tests/conftest.py apaga el contexto de metadatos; aquí se reactiva antes de indexar.
    monkeypatch.setattr("docuchat.index.indexer.make_meta_contextualizer", make_meta_contextualizer)
    services.jobs.start()
    services.jobs.wait(services.jobs.latest().id)
    page = client.get("/indexed/contrato_servicios.pdf").text
    assert "Contexto: Documento «contrato_servicios.pdf»." in page


def test_404(ingested: TestClient) -> None:
    assert ingested.get("/indexed/nope.pdf").status_code == 404


def test_enlaces(ingested: TestClient) -> None:
    page = ingested.get("/documents").text
    for doc in ingested.get("/api/documents").json():
        assert f'href="/indexed/{quote(doc["source"])}"' in page
        assert "indexed_url" not in doc  # la API no cambia


def test_copias_exactas_141() -> None:
    pares = {
        ASSETS / "200" / "indexed.html": TEMPLATES / "indexed.html",
        ASSETS / "200" / "documents.html": TEMPLATES / "documents.html",  # rediseño 200
        ASSETS / "200" / "style.css": STATIC / "style.css",  # rediseño 200
    }
    for origen, destino in pares.items():
        assert origen.read_bytes() == destino.read_bytes(), f"{destino.name} difiere de {origen}"
