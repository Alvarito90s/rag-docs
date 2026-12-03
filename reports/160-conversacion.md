# Informe 160 · Conversación: reescritura de la pregunta e historial
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `src/docuchat/generation/condense.py` (nuevo): `CONDENSE_PROMPT`, `Turn`, `build_condense_messages` (últimos `max_turns`, sin marcas `[n]`), `clean_condensed` (primera línea, sin prefijo ni comillas; vuelve a la pregunta original si queda vacía o es demasiado larga) y `Condenser`.
- `src/docuchat/config.py`: `conversation_enabled=False`, `conversation_max_turns=4` y `condense_max_chars=400`.
- `src/docuchat/generation/answer.py`:
  - `Answer.query`;
  - `Answerer(condenser)` y `standalone`;
  - `finalize(query)`;
  - `ask(history)`: busca y responde con la pregunta reescrita;
  - `build_answerer` crea el `Condenser` solo con el flag activado, reutilizando el mismo `ChatModel`.
- `src/docuchat/api/routes_api.py`: `TurnIn`, `AskRequest.history` (máximo 20), evento `query` cuando la pregunta cambia (antes de los tokens y dentro del `try`) y `query` en `done`.
- `src/docuchat/api/routes_web.py`: `index` pasa `conversation_enabled`.
- `templates/index.html`, `static/app.js` y `static/style.css`: copiados de `tasks/assets/160/`, con `data-conversation`, hilo `#thread`, pregunta actual, «Buscado como: …» y `#new-conversation`.
- Cambio autorizado: las copias exactas de `test_evidence.py`, `test_indexed.py` y `test_pinned_api.py` apuntan a `tasks/assets/160/`.
- Tests nuevos: `tests/generation/test_condense.py` (8 funciones, 11 ítems) y `tests/api/test_conversation_api.py` (5).

## Verificación
- `uv run pytest -q tests/generation/test_condense.py tests/api/test_conversation_api.py` → 16 passed
- `uv run pytest -q` → 732 passed
- `uv run ruff check .`, `ruff format --check .` y `uv run mypy src` → sin errores
- Navegador, con el flag activado y modelos falsos (oMLX apagado):
  - «¿Cuánto cuesta el contrato?» y después «¿Y la garantía?»;
  - el primer turno pasa al hilo (sin las citas `[n]`, que ya no enlazan);
  - sobre la respuesta aparecen «¿Y la garantía?» y «Buscado como: ¿Qué garantía ofrece el contrato de servicios?», y las fuentes pasan a las páginas 3 y 4;
  - «Nueva conversación» vacía el hilo, oculta la respuesta y devuelve el foco a la pregunta;
  - las peticiones de la sesión devuelven 200; los `ERR_CONNECTION_REFUSED` de la consola son de reinicios anteriores del servidor de prueba.

## Decisiones que tomé
- **Junté las antiguas 160 (reescritura) y 161 (historial en la API y la web)** en una sola spec: por separado, ninguna de las dos se puede usar ni probar. La persistencia en SQLite pasa a la 161 y la evaluación, a la 162.
- **La pregunta reescrita se usa también para generar**, no solo para buscar: así el LLM responde a «¿Qué garantía…?» y no a «¿Y la garantía?» sin contexto. `Answer.question` conserva la original.
- **Las respuestas «no lo sé» no entran en el historial**: no aportan nada a la reescritura y podrían arrastrar el error a la pregunta siguiente.
- **Después de la verificación añadí dos cosas**: la pregunta actual sobre la respuesta y quitar las citas `[n]` en el hilo. Sin la primera no se ve qué pregunta produjo la respuesta, porque el cuadro de texto se vacía.

## Bloqueos y dudas
- Ninguno. Que la reescritura mejore de verdad las preguntas de seguimiento con Qwen 3.6 se mide en la 162 (H11), con oMLX.
