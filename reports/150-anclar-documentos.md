# Informe 150 · Anclar documentos (documento completo)
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `src/docuchat/generation/pinned.py` (nuevo): `PinnedContext`, `resolve_source`, `page_results`, `context_chars` y `load_pinned`.
- `src/docuchat/config.py`: `pinned_max_chars = 24000`.
- `src/docuchat/generation/answer.py`:
  - `Answer.notes`;
  - `Answerer(documents_dir, pinned_max_chars)` y `retrieve_pinned`;
  - `stream` usa `max(context_max_chars, pinned_max_chars)`;
  - `finalize(notes)` y `ask(pinned)`;
  - `build_answerer` pasa la carpeta y el tope.
- `src/docuchat/api/routes_api.py`: `AskRequest.pinned` (máximo 10), `retrieve_pinned` en `/api/ask` y `notes` en `done`.
- `src/docuchat/api/routes_web.py`: `index` pasa `documents` a la plantilla.
- `src/docuchat/cli.py`: `ask --pin` (repetible) y `Aviso: …` en stderr.
- `templates/index.html`, `static/app.js` y `static/style.css`: copiados de `tasks/assets/150/`, con el selector «Responder con», el envío de `pinned` y los avisos en `#warning`.
- Cambio autorizado: `tests/api/test_evidence.py` y `tests/api/test_indexed.py` comprueban las copias contra `tasks/assets/150/`.
- Tests nuevos: `tests/generation/test_pinned.py` (10), `tests/api/test_pinned_api.py` (5) y `tests/test_cli_pin.py` (1).

## Verificación
- `uv run pytest -q tests/generation/test_pinned.py tests/api/test_pinned_api.py tests/test_cli_pin.py` → 16 passed
- `uv run pytest -q` → 716 passed
- `uv run ruff check .`, `ruff format --check .` y `uv run mypy src` → sin errores
- Ningún archivo de `src/` llega a 300 líneas: `cli.py` tiene 266.
- Navegador, con modelos falsos y oMLX apagado:
  - con «el documento completo: contrato_servicios.pdf», las fuentes son la p. 1 y la p. 2 del contrato;
  - el panel de evidencia muestra la página 2 entera (736 caracteres).

## Decisiones que tomé
- **Tope propio para anclar** (`pinned_max_chars=24000`). Con `context_max_chars=6000` solo cabrían documentos de 1 o 2 páginas. `stream` usa el mayor de los dos topes; la búsqueda normal ya viene recortada por `retrieve`, así que no cambia.
- **Se lee el documento del disco, página a página**, en vez de juntar sus chunks de Chroma. Los chunks se solapan 120 caracteres y llevan contexto antepuesto; las páginas son el texto limpio y una cita por página.
- **Si caben unos documentos y otros no**, se usan los que caben y se avisa de los demás. Solo si no cabe ninguno se vuelve a la búsqueda normal.
- **La CLI sigue llamando a `build_answerer(s, retriever=..., top_k=...)`**, porque los tests de `test_cli.py` la parchean con esa firma. `pinned` se pasa a `ask`.
- **Error mío al escribir la spec, corregido:** daba el contrato por de 3 páginas y tiene 4 con texto. Los tests 1 y 5 y la spec se corrigieron con el valor real.

## Bloqueos y dudas
- Ninguno. H10 (si responder con el documento completo mejora las preguntas globales) necesita oMLX.
