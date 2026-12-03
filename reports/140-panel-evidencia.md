# Informe 140 · Panel de evidencia
Estado: COMPLETADA

Hoy no había obrero: el cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `src/docuchat/api/routes_api.py`: función nueva `source_to_dict(source, result)`. `answer_to_dict` añade a cada fuente `text`, `context`, `heading` y `rerank_score` del bloque `answer.context[number - 1]`.
- `src/docuchat/api/templates/index.html`, `static/app.js` y `static/style.css`: copiados de `tasks/assets/140/`.
  - Panel `#evidence`, `showEvidence` y `highlight`.
  - Clic en `[n]` o en una fuente; Ctrl, Cmd o Mayús siguen abriendo el PDF.
  - Cierre con Esc o ×.
  - Rejilla de dos columnas a partir de 961 px.
  - Variable `--mark` para modo claro y oscuro.
- `tests/api/test_web.py`: cambio autorizado. `DESTINOS_056` deja solo `base.html`; los otros tres se comprueban contra `tasks/assets/140/`.
- `tests/api/test_evidence.py`: 6 tests nuevos.

## Verificación
- `uv run pytest -q tests/api/test_evidence.py` → 6 passed
- `uv run pytest -q` → 692 passed
- `uv run ruff check .`, `ruff format --check .` y `uv run mypy src` → sin errores
- Navegador (H9): oMLX estaba apagado, así que la prueba se hizo con la app real y un embedder y un LLM falsos sobre `samples/`.
  - La cita `[1]` abre el fragmento de `contrato_servicios.pdf` p. 2 con "precio" resaltado y el contexto visible. La fuente 2 abre la p. 3 con "garantía" resaltada.
  - El enlace del panel apunta a `/files/contrato_servicios.pdf#page=3`.
  - Esc cierra el panel y quita las marcas.
  - Con 375 px y modo oscuro, el panel va debajo, sin scroll horizontal.
  - La consola no muestra errores.

## Decisiones que tomé
- El panel muestra el texto **original** del chunk, no `index_text`, y el contexto aparte en cursiva. Así queda claro qué está en el documento y qué es contexto añadido al indexar.
- El resaltado no lleva lista de stopwords en el servidor: es una lista corta en `app.js`, porque solo afecta a la presentación. Se resaltan las palabras de 4 letras o más y cualquier token con dígitos (por ejemplo, "17" en "E-17").
- Sin flag: la respuesta del LLM no cambia. Solo se añaden claves al evento `done`, y los tests existentes comprueban las claves una a una.

## Bloqueos y dudas
- Ninguno. Queda pendiente repetir H9 con oMLX encendido, para ver el panel con la relevancia del rerank.
