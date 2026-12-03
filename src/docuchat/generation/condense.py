"""Reescritura de la pregunta con el historial de la conversación (spec 160)."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from docuchat.generation.llm_client import ChatModel
from docuchat.generation.prompts import Message

CONDENSE_PROMPT = (
    "Reescribe la última pregunta del usuario para que se entienda sin la conversación "
    "anterior. Sustituye pronombres y referencias ('eso', 'el otro', '¿y el K2?') por lo que "
    "significan según la conversación. Si ya se entiende sola, devuélvela igual. "
    "No la respondas. Escribe solo la pregunta reescrita, en el idioma de la pregunta."
)

CITATION_MARK = re.compile(r"\s*\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]")
PREFIX = re.compile(r"^\s*(pregunta reescrita|pregunta)\s*:\s*", re.IGNORECASE)
QUOTES = {'"': '"', "«": "»", "“": "”", "'": "'"}


@dataclass(frozen=True)
class Turn:
    """Un turno anterior: la pregunta del usuario y el texto de la respuesta."""

    question: str
    answer: str


def build_condense_messages(
    history: Sequence[Turn], question: str, max_turns: int
) -> list[Message]:
    """Sistema + conversación (últimos max_turns, sin marcas de cita) + última pregunta."""
    lines: list[str] = []
    for turn in list(history)[-max_turns:]:
        lines.append(f"Usuario: {turn.question.strip()}")
        lines.append(f"Asistente: {CITATION_MARK.sub('', turn.answer).strip()}")
    conversation = "\n".join(lines)
    return [
        {"role": "system", "content": CONDENSE_PROMPT},
        {
            "role": "user",
            "content": (
                f"Conversación:\n{conversation}\n\n"
                f"Última pregunta: {question.strip()}\n\nPregunta reescrita:"
            ),
        },
    ]


def clean_condensed(text: str, fallback: str, max_chars: int) -> str:
    """Primera línea sin prefijo ni comillas; fallback si queda vacía o es demasiado larga."""
    line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    line = PREFIX.sub("", line).strip()
    if len(line) >= 2 and QUOTES.get(line[0]) == line[-1]:
        line = line[1:-1].strip()
    if not line or len(line) > max_chars:
        return fallback
    return line


class Condenser:
    """Convierte la última pregunta en una pregunta autónoma usando el historial."""

    def __init__(self, chat: ChatModel, *, max_turns: int, max_chars: int) -> None:
        self._chat = chat
        self._max_turns = max_turns
        self._max_chars = max_chars

    def condense(self, history: Sequence[Turn], question: str) -> str:
        """La pregunta reescrita; sin historial, la misma pregunta sin llamar al LLM."""
        if not history:
            return question
        messages = build_condense_messages(history, question, self._max_turns)
        raw = "".join(self._chat.stream(messages))
        return clean_condensed(raw, question, self._max_chars)
