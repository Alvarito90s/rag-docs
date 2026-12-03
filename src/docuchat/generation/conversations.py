"""Conversaciones guardadas en SQLite (spec 161)."""

import re
import sqlite3
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

TITLE_MAX_CHARS = 80

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS turns (
    conversation_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    query TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (conversation_id, position)
);
"""


@dataclass(frozen=True)
class StoredTurn:
    """Un turno respondido."""

    question: str
    answer: str
    query: str


@dataclass(frozen=True)
class ConversationSummary:
    """Fila del listado de conversaciones."""

    id: str
    title: str
    created_at: str
    updated_at: str
    turns: int


@dataclass(frozen=True)
class Conversation:
    """Conversación completa con sus turnos en orden."""

    id: str
    title: str
    created_at: str
    updated_at: str
    turns: list[StoredTurn]


def make_title(question: str) -> str:
    """Primera pregunta sin espacios repetidos, cortada a TITLE_MAX_CHARS con '…'."""
    text = re.sub(r"\s+", " ", question).strip()
    if len(text) <= TITLE_MAX_CHARS:
        return text
    return text[: TITLE_MAX_CHARS - 1].rstrip() + "…"


class ConversationStore:
    """Tablas `conversations` y `turns`; una conexión por operación (varios hilos)."""

    def __init__(self, db_path: Path, clock: Callable[[], datetime] | None = None) -> None:
        self._path = db_path
        self._clock = clock or (lambda: datetime.now(UTC))
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._path)
        try:
            with conn:  # commit al salir sin error, rollback si falla
                yield conn
        finally:
            conn.close()

    def _now(self) -> str:
        return self._clock().isoformat(timespec="microseconds")

    def append(self, conversation_id: str | None, turn: StoredTurn) -> str:
        """Añade el turno; crea la conversación si el id es None o no existe."""
        now = self._now()
        with self._connect() as conn:
            exists = conversation_id is not None and (
                conn.execute(
                    "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
                ).fetchone()
                is not None
            )
            if not exists or conversation_id is None:
                conversation_id = uuid.uuid4().hex
                conn.execute(
                    "INSERT INTO conversations (id, title, created_at, updated_at)"
                    " VALUES (?, ?, ?, ?)",
                    (conversation_id, make_title(turn.question), now, now),
                )
            (position,) = conn.execute(
                "SELECT COALESCE(MAX(position), -1) + 1 FROM turns WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            conn.execute(
                "INSERT INTO turns (conversation_id, position, question, answer, query,"
                " created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (conversation_id, position, turn.question, turn.answer, turn.query, now),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id)
            )
        return conversation_id

    def get(self, conversation_id: str) -> Conversation | None:
        """Conversación con sus turnos por posición, o None."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if row is None:
                return None
            turns = conn.execute(
                "SELECT question, answer, query FROM turns WHERE conversation_id = ?"
                " ORDER BY position",
                (conversation_id,),
            ).fetchall()
        cid, title, created_at, updated_at = row
        return Conversation(cid, title, created_at, updated_at, [StoredTurn(*t) for t in turns])

    def list(self, limit: int) -> list[ConversationSummary]:
        """Las `limit` conversaciones más recientes (por updated_at)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.id, c.title, c.created_at, c.updated_at,"
                " (SELECT COUNT(*) FROM turns t WHERE t.conversation_id = c.id)"
                " FROM conversations c ORDER BY c.updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [ConversationSummary(*row) for row in rows]

    def delete(self, conversation_id: str) -> bool:
        """Borra la conversación y sus turnos; False si no existía."""
        with self._connect() as conn:
            deleted = conn.execute(
                "DELETE FROM conversations WHERE id = ?", (conversation_id,)
            ).rowcount
            conn.execute("DELETE FROM turns WHERE conversation_id = ?", (conversation_id,))
        return deleted > 0
