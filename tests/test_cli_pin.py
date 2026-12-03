"""Test de la spec 150: docuchat ask --pin."""

import os
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docuchat.cli import app
from docuchat.config import get_settings
from docuchat.generation import answer as answer_mod
from docuchat.index import indexer as indexer_mod
from docuchat.retrieval import searcher as searcher_mod

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
runner = CliRunner()


class FakeEmbedder:
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[float(len(t)), 1.0, 0.5] for t in texts]


class FakeChat:
    def stream(self, messages: Sequence[object]) -> Iterator[str]:
        yield "Dato [2]."


@pytest.fixture()
def pin_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    for key in list(os.environ):
        if key.startswith("DOCUCHAT_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DOCUCHAT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DOCUCHAT_DOCUMENTS_DIR", str(SAMPLES))
    monkeypatch.setattr(
        "docuchat.cli.build_indexer",
        lambda s: indexer_mod.build_indexer(s, embedder=FakeEmbedder()),
    )
    monkeypatch.setattr(
        "docuchat.cli.build_searcher",
        lambda s: searcher_mod.build_searcher(s, embedder=FakeEmbedder()),
    )
    monkeypatch.setattr(
        "docuchat.cli.build_answerer",
        lambda s, retriever, top_k: answer_mod.build_answerer(
            s, retriever=retriever, chat=FakeChat(), top_k=top_k
        ),
    )
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.usefixtures("pin_env")
def test_ask_pin() -> None:
    assert runner.invoke(app, ["ingest"]).exit_code == 0
    result = runner.invoke(app, ["ask", "q", "--pin", "contrato_servicios.pdf"])
    assert result.exit_code == 0
    assert "[2] contrato_servicios.pdf, p. 2" in result.output
    result = runner.invoke(app, ["ask", "q", "--pin", "nope.pdf"])
    assert result.exit_code == 0
    assert "Aviso: «nope.pdf» no se encuentra" in result.output
