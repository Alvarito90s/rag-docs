"""Reescritura de preguntas de seguimiento en la evaluación (spec 162)."""

from collections.abc import Sequence

from docuchat.config import Settings
from docuchat.evaluation.dataset import EvalQuestion
from docuchat.evaluation.runner import Rewrite
from docuchat.generation.condense import Condenser, Turn
from docuchat.generation.llm_client import ChatModel, make_chat_model


def make_rewriter(
    settings: Settings, questions: Sequence[EvalQuestion], chat: ChatModel | None = None
) -> Rewrite | None:
    """Reescritura con memoria; None sin conversation_enabled o sin preguntas con historial."""
    if not settings.conversation_enabled or not any(q.history for q in questions):
        return None
    condenser = Condenser(
        chat or make_chat_model(settings),
        max_turns=settings.conversation_max_turns,
        max_chars=settings.condense_max_chars,
    )
    cache: dict[tuple[str, tuple[Turn, ...]], str] = {}

    def rewrite(question: str, history: Sequence[Turn]) -> str:
        key = (question, tuple(history))
        if key not in cache:
            cache[key] = condenser.condense(history, question)
        return cache[key]

    return rewrite
