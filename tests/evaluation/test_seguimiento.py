"""Tests de la spec 162: evaluación de preguntas de seguimiento."""

import os
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from docuchat.config import Settings
from docuchat.evaluation.conversation import make_rewriter
from docuchat.evaluation.dataset import EvalQuestion, EvalTurn, load_questions
from docuchat.evaluation.run import run_variant
from docuchat.evaluation.runner import evaluate_generation, evaluate_retrieval
from docuchat.evaluation.variants import VARIANTS
from docuchat.generation.answer import Answer
from docuchat.generation.condense import Turn
from docuchat.models import Chunk, SearchResult, make_chunk_id
from docuchat.retrieval.searcher import SearchMode

ROOT = Path(__file__).resolve().parents[2]
SAMPLES_V2 = ROOT / "samples_v2"

CON = EvalQuestion(
    id="s01",
    question="¿Y su teléfono?",
    history=[EvalTurn(question="¿Color del piloto del K3 Pro?", answer="Azul [1].")],
    expected_doc="manual_hervidor_k3.pdf",
    expected_page=6,
    answer_keywords=["900"],
    answerable=True,
    category="seguimiento",
)
SIN = EvalQuestion(
    id="l01",
    question="¿Plazo de preaviso?",
    expected_doc="contrato_mantenimiento.pdf",
    expected_page=5,
    answer_keywords=["60"],
    answerable=True,
)


class FakeSearcher:
    def __init__(self) -> None:
        self.queries: list[str] = []

    def search(self, query: str, top_k: int, mode: SearchMode) -> list[SearchResult]:
        self.queries.append(query)
        return []


class FakeChat:
    def __init__(self, text: str = "«¿Cuál es el teléfono de soporte del K3 Pro?»") -> None:
        self.text = text
        self.calls = 0

    def stream(self, messages: Sequence[object]) -> Iterator[str]:
        self.calls += 1
        yield self.text


class FakeEmbedder:
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[float(len(t)), 1.0, 0.5] for t in texts]


def test_dataset_seguimiento() -> None:
    qs = load_questions(ROOT / "eval" / "questions_seguimiento.jsonl")
    assert [q.id for q in qs] == [f"s{i:02d}" for i in range(1, 11)]
    for q in qs:
        assert q.answerable and q.category == "seguimiento"
        assert len(q.history) == 1
        assert (SAMPLES_V2 / str(q.expected_doc)).is_file()


def test_turno_valida() -> None:
    with pytest.raises(ValidationError):
        EvalTurn(question="", answer="a")
    assert SIN.history == []


def test_v2_sin_historial() -> None:
    qs = load_questions(ROOT / "eval" / "questions_v2.jsonl")
    assert len(qs) == 80
    assert all(q.history == [] for q in qs)


def test_retrieval_reescribe() -> None:
    searcher = FakeSearcher()
    calls: list[str] = []

    def rewrite(question: str, history: Sequence[Turn]) -> str:
        calls.append(question)
        return "R:" + question

    evaluate_retrieval(
        searcher,  # type: ignore[arg-type]
        [CON, SIN],
        SearchMode.HYBRID,
        chunk_size=800,
        chunks=1,
        rewrite=rewrite,
    )
    assert searcher.queries == ["R:¿Y su teléfono?", "¿Plazo de preaviso?"]
    assert calls == ["¿Y su teléfono?"]


def test_retrieval_sin_rewrite() -> None:
    searcher = FakeSearcher()
    evaluate_retrieval(
        searcher,  # type: ignore[arg-type]
        [CON],
        SearchMode.HYBRID,
        chunk_size=800,
        chunks=1,
    )
    assert searcher.queries == ["¿Y su teléfono?"]


def test_generacion_pasa_historial() -> None:
    received: list[Any] = []

    class FakeAnswerer:
        def ask(self, question: str, on_token: Any = None, history: Any = ()) -> Answer:
            received.append(list(history))
            chunk = Chunk(
                chunk_id=make_chunk_id("a.md", 1, 0),
                source="a.md",
                doc_sha256="a" * 64,
                page=1,
                position=0,
                text="x",
            )
            return Answer(
                question=question,
                text="x",
                sources=[],
                invalid_citations=[],
                no_answer=False,
                context=[SearchResult(chunk=chunk, rank=1, score=0.1)],
            )

    evaluate_generation(FakeAnswerer(), [CON, SIN])  # type: ignore[arg-type]
    assert received == [[Turn("¿Color del piloto del K3 Pro?", "Azul [1].")], []]


def test_make_rewriter(settings: Settings) -> None:
    assert make_rewriter(settings, [CON], FakeChat()) is None
    on = settings.model_copy(update={"conversation_enabled": True})
    assert make_rewriter(on, [SIN], FakeChat()) is None
    chat = FakeChat()
    rewrite = make_rewriter(on, [CON, SIN], chat)
    assert rewrite is not None
    history = [Turn("¿Color del piloto del K3 Pro?", "Azul [1].")]
    first = rewrite("¿Y su teléfono?", history)
    assert first == "¿Cuál es el teléfono de soporte del K3 Pro?"
    assert rewrite("¿Y su teléfono?", history) == first
    assert chat.calls == 1


def test_variantes() -> None:
    assert VARIANTS["conversacion"] == {"conversation_enabled": True}
    assert VARIANTS["sin_conversacion"] == {"conversation_enabled": False}


def test_run_variant_conversacion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith("DOCUCHAT_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    questions = load_questions(ROOT / "eval" / "questions_seguimiento.jsonl")[:2]
    chat = FakeChat()
    result = run_variant(
        Settings(documents_dir=SAMPLES_V2),
        questions,
        variant="conversacion",
        chunk_sizes=[800],
        modes=[SearchMode.HYBRID, SearchMode.BM25],
        data_root=tmp_path / "ev",
        generation_chunk_size=None,
        embedder=FakeEmbedder(),
        chat=chat,
    )
    assert chat.calls == 2
    assert len(result.retrieval) == 2
