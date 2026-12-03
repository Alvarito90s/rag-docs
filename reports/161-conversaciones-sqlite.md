# Informe 161 · Conversaciones guardadas en SQLite
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `src/docuchat/generation/conversations.py` (nuevo):
  - `StoredTurn`, `ConversationSummary`, `Conversation`, `make_title` y `ConversationStore`;
  - `ConversationStore` tiene `append`, `get`, `list` y `delete`, y abre una conexión SQLite por operación.
- `src/docuchat/api/routes_conversations.py` (nuevo): `GET /api/conversations`, `GET /api/conversations/{id}` y `DELETE /api/conversations/{id}`. Los tres dan 404 con el flag apagado.
- `src/docuchat/config.py`: `conversations_list_max=50` y la propiedad `conversations_path`.
- `src/docuchat/api/app.py`: `Services.conversations` (solo con `conversation_enabled`) y registro del router nuevo.
- `src/docuchat/api/routes_api.py`: `AskRequest.conversation_id`; guarda el turno si la respuesta no es «no lo sé» y añade `conversation_id` al evento `done`.
- `templates/index.html`, `static/app.js` y `static/style.css` se copian de `tasks/assets/161/`:
  - lista «Conversaciones guardadas» con las opciones retomar y borrar;
  - `/?c=<id>`;
  - el historial que se envía se recorta a los últimos 20 turnos.
- Cambio autorizado: las copias exactas de `test_evidence.py`, `test_indexed.py`, `test_pinned_api.py` y `test_conversation_api.py` apuntan a `tasks/assets/161/`.
- Tests nuevos:
  - `tests/generation/test_conversations.py` (7);
  - `tests/api/test_conversations_api.py` (8).

## Verificación
- `uv run pytest -q tests/generation/test_conversations.py tests/api/test_conversations_api.py` → 15 passed
- `uv run pytest -q` → 756 passed
- `uv run ruff check .`, `ruff format --check .` y `uv run mypy src` → sin errores. El archivo más largo de los tocados es `routes_api.py`, con 233 líneas.
- Navegador, con el flag activado y modelos falsos (oMLX apagado):
  - dos preguntas en la misma conversación; la URL pasa a `/?c=<id>` y la lista muestra «2 turnos»;
  - al recargar, el hilo vuelve con los dos turnos y la conversación queda marcada en la lista;
  - «Nueva conversación» vuelve a `/`; una pregunta nueva crea otra conversación;
  - retomar la primera desde la lista carga sus 2 turnos y cambia la URL;
  - «Borrar» (tras confirmar) la quita de la lista y vuelve a `/`;
  - abrir `/?c=<id borrado>` muestra «Error: la conversación ya no existe» y vuelve a `/`;
  - a 375 px no hay desbordamiento horizontal.

## Decisiones que tomé
- **El historial lo sigue mandando el cliente**, como en la 160. El servidor solo guarda: así `/api/ask` no cambia de contrato y la reescritura recibe lo mismo con y sin SQLite.
- **Un `conversation_id` desconocido empieza una conversación nueva** en lugar de dar error. Pasa si se borra en otra pestaña, y el stream SSE ya ha empezado cuando se guarda.
- **Las respuestas «no lo sé» no se guardan**, igual que no entran en el historial en la 160.
- **Recorte a 20 turnos en `app.js`**: corrige un fallo latente de la 160. Con más de 20 turnos, `AskRequest.history` respondía 422. La reescritura solo usa los últimos 4.
- **Los demás tests de copias exactas también apuntan a 161**: la spec solo nombraba el de `test_conversation_api.py` y la corregí, porque `test_evidence.py`, `test_pinned_api.py` y `test_indexed.py` comparan los mismos archivos.

## Bloqueos y dudas
- Ninguno. Como todo va detrás de `conversation_enabled`, solo se usa si H11 lo activa o el humano lo enciende a mano.
