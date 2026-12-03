# 140 · Panel de evidencia
Fase: 14 · Depende de: 130 (v1.1.0)

## Objetivo
Hoy, una cita `[n]` lleva a la página del PDF, pero no al trozo concreto que se usó. Con esta spec, al pulsarla se abre un panel lateral con:
- el fragmento exacto que vio el LLM, con las palabras de la pregunta resaltadas;
- el documento, la página, el apartado y la relevancia del rerank;
- un enlace para abrir el documento en esa página.

Así, comprobar un dato pasa de buscarlo en el PDF a leerlo en el panel. Origen: punto 8 de `docs/PROPUESTA-v1.2.md`.

No hay flag: la respuesta del LLM no cambia. Solo cambia lo que el evento `done` devuelve de cada fuente y la página web.

## Archivos
- modificar: `src/docuchat/api/routes_api.py` (solo `answer_to_dict`)
- copiar tal cual desde `tasks/assets/140/`: `src/docuchat/api/templates/index.html`, `src/docuchat/api/static/app.js` y `src/docuchat/api/static/style.css`
- modificar: `tests/api/test_web.py` (solo el cambio autorizado de abajo)
- crear: `tests/api/test_evidence.py`

## Interfaz
Cada elemento de `sources` en el evento `done` añade cuatro claves a las de ahora. Se toman de `answer.context[number - 1]`, que es el bloque `[n]` del contexto:
```python
{
    "number": 1, "source": "...", "page": 3, "url": "/files/...#page=3",   # como ahora
    "text": result.chunk.text,              # texto original, sin el contexto antepuesto
    "context": result.chunk.context,        # "" si no hay
    "heading": result.chunk.heading,        # None si no hay
    "rerank_score": result.rerank_score,    # None sin rerank
}
```

## Comportamiento en la web (lo implementa `app.js` del asset)
1. Las citas `[n]` del texto y los enlaces de la lista "Fuentes" llevan `data-n`. Un clic normal abre el panel. Con Ctrl, Cmd, Mayús o Alt, o con el botón central, se abre el PDF como siempre (los `href` no cambian).
2. El panel muestra:
   - `[n] · documento · p. N · apartado · relevancia 0.87`; el apartado y la relevancia, solo si existen;
   - el contexto, si no está vacío;
   - el fragmento con `<mark>` en los términos de la pregunta: palabras de 4 letras o más, sin tildes ni mayúsculas, que no estén en la lista de palabras vacías, y cualquier token con dígitos de 2 caracteres o más;
   - el enlace "Abrir {documento} en la página {N}".
3. Se cierra con su botón ×, con Esc o al hacer una pregunta nueva. La cita activa queda marcada.
4. A partir de 961 px de ancho, el panel va a la derecha (360 px) y se queda fijo al hacer scroll. Con 960 px o menos, aparece debajo de la respuesta. Usa las variables de color existentes y una nueva, `--mark`, con valor propio en modo oscuro.
5. Todo el texto se escapa antes de insertarlo; solo se generan `<mark>` y `<a>` propios.

## Cambio autorizado en tests existentes
`tests/api/test_web.py`: en `DESTINOS_056` solo queda `base.html`. `app.js`, `style.css` e `index.html` pasan a comprobarse contra `tasks/assets/140/` en el test nuevo. No cambia nada más.

## Tests obligatorios
`tests/api/test_evidence.py`, con los fixtures de `tests/api/conftest.py`.
1. `test_done_incluye_fragmento`: con `ingested`, en el `done` de `/api/ask`, `sources[0]` tiene `text`, `context` y `heading` iguales a los del primer resultado de `services.searcher.search("pregunta", 1)`, y la clave `rerank_score` existe.
2. `test_answer_to_dict_usa_el_bloque_citado`: un `Answer` con 2 resultados de contexto (el segundo con `rerank_score=0.9`, `context="Ctx"` y `heading="H"`) y `sources=[Source(2, ...)]` → `sources[0]` tiene el `text` del segundo chunk, `context == "Ctx"`, `heading == "H"` y `rerank_score == 0.9`.
3. `test_answer_to_dict_sin_rerank`: con `rerank_score=None` y sin contexto → `rerank_score is None`, `context == ""` y `heading is None`.
4. `test_index_tiene_panel`: `GET /` contiene `id="evidence"`, `id="evidence-text"`, `id="evidence-open"` y `id="evidence-close"`, y conserva `id="ask-form"`, `id="answer"` e `id="sources"`.
5. `test_app_js_panel`: `GET /static/app.js` contiene `function showEvidence`, `function highlight` y `data-n`.
6. `test_copias_exactas_140`: `index.html`, `app.js` y `style.css` son idénticos, byte a byte, a los de `tasks/assets/140/`.

## Aceptación
- [ ] `uv run pytest -q tests/api/test_evidence.py` → 6 passed
- [ ] `uv run pytest -q` pasa entero (686 + 6 = 692)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] En el navegador, con la app y oMLX:
  - preguntar y pulsar una cita y una fuente abre el panel con el fragmento resaltado;
  - Esc lo cierra;
  - en modo oscuro se ve bien;
  - con 375 px de ancho, el panel va debajo.

## Fuera de alcance
No cambies el prompt, el contexto ni `/api/search`. El texto indexado de cada documento es la spec 141.
