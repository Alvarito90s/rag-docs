"""Rutas de /api/conversations: listar, ver y borrar conversaciones guardadas (spec 161)."""

from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Response

from docuchat.api.app import ServicesDep
from docuchat.generation.conversations import ConversationStore

router = APIRouter(prefix="/api/conversations")


def require_store(services: ServicesDep) -> ConversationStore:
    """El almacén de conversaciones, o 404 si el flag está apagado."""
    if services.conversations is None:
        raise HTTPException(status_code=404, detail="Conversaciones desactivadas")
    return services.conversations


@router.get("")
def list_conversations(services: ServicesDep) -> list[dict[str, object]]:
    """Conversaciones más recientes primero."""
    store = require_store(services)
    return [asdict(c) for c in store.list(services.settings.conversations_list_max)]


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, services: ServicesDep) -> dict[str, object]:
    """Conversación con sus turnos; 404 si no existe."""
    conversation = require_store(services).get(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")
    return asdict(conversation)


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, services: ServicesDep) -> Response:
    """Borra la conversación; 404 si no existe."""
    if not require_store(services).delete(conversation_id):
        raise HTTPException(status_code=404, detail="Conversación no encontrada")
    return Response(status_code=204)
