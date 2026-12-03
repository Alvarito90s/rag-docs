"""Tests de la spec 161: ConversationStore en SQLite."""

import re
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docuchat.generation.conversations import ConversationStore, StoredTurn, make_title

T = StoredTurn("¿Precio del contrato?", "4.800 euros [1].", "¿Precio del contrato?")


def fake_clock() -> Callable[[], datetime]:
    """Reloj que avanza un segundo por llamada."""
    state = {"now": datetime(2026, 11, 27, 10, 0, tzinfo=UTC)}

    def tick() -> datetime:
        state["now"] += timedelta(seconds=1)
        return state["now"]

    return tick


@pytest.fixture()
def store(tmp_path: Path) -> ConversationStore:
    return ConversationStore(tmp_path / "conv.sqlite3", clock=fake_clock())


def test_append_crea(store: ConversationStore) -> None:
    cid = store.append(None, T)
    assert re.fullmatch(r"[0-9a-f]{32}", cid)
    conv = store.get(cid)
    assert conv is not None
    assert conv.title == make_title(T.question)
    assert conv.turns == [T]


def test_append_existente(store: ConversationStore) -> None:
    cid = store.append(None, StoredTurn("q1", "a1", "q1"))
    assert store.append(cid, StoredTurn("q2", "a2", "Q2")) == cid
    assert store.append(cid, StoredTurn("q3", "a3", "q3")) == cid
    conv = store.get(cid)
    assert conv is not None
    assert [t.question for t in conv.turns] == ["q1", "q2", "q3"]
    assert conv.turns[1].query == "Q2"
    assert conv.updated_at > conv.created_at


def test_append_id_desconocido(store: ConversationStore) -> None:
    cid = store.append("no-existe", T)
    assert cid != "no-existe"
    assert store.get("no-existe") is None
    assert store.get(cid) is not None


def test_titulo() -> None:
    assert make_title("  a   b ") == "a b"
    long = make_title("palabra " * 25)
    assert len(long) == 80
    assert long.endswith("…")


def test_list_orden_y_limite(store: ConversationStore) -> None:
    a = store.append(None, StoredTurn("a", "x", "a"))
    b = store.append(None, StoredTurn("b", "x", "b"))
    c = store.append(None, StoredTurn("c", "x", "c"))
    assert [s.id for s in store.list(10)] == [c, b, a]
    store.append(a, StoredTurn("a2", "x", "a2"))
    listed = store.list(2)
    assert [s.id for s in listed] == [a, c]
    assert listed[0].turns == 2 and listed[1].turns == 1


def test_delete(store: ConversationStore, tmp_path: Path) -> None:
    cid = store.append(None, T)
    store.append(cid, T)
    assert store.delete(cid) is True
    assert store.delete(cid) is False
    assert store.get(cid) is None
    with sqlite3.connect(tmp_path / "conv.sqlite3") as conn:
        assert conn.execute("SELECT COUNT(*) FROM turns").fetchone() == (0,)


def test_persistencia(tmp_path: Path) -> None:
    cid = ConversationStore(tmp_path / "conv.sqlite3").append(None, T)
    conv = ConversationStore(tmp_path / "conv.sqlite3").get(cid)
    assert conv is not None and conv.turns == [T]
