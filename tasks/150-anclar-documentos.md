# 150 · Anclar documentos (documento completo)
Fase: 15 · Depende de: 141

## Objetivo
Algunas preguntas necesitan el documento entero, no los 5 fragmentos más parecidos: "¿qué riesgos ves en este contrato?" o "¿qué falta en esta propuesta?". Con esta spec se puede **anclar** uno o varios documentos. Su texto entra completo en el contexto, página a página, y cada página es un bloque `[n]`, así que las citas siguen resolviéndose a documento y página.

Si un documento no cabe en `pinned_max_chars`, se avisa y se usa la búsqueda normal. Origen: punto 5 de `docs/PROPUESTA-v1.2.md` (el "Document Pinning" de AnythingLLM y el "Full context mode" de Open WebUI).

No hay flag global: solo actúa si la petición ancla algo. Sin documentos anclados, todo es idéntico a ahora.

## Archivos
- crear: `src/docuchat/generation/pinned.py`
- modificar:
  - `src/docuchat/config.py` (solo `pinned_max_chars`);
  - `src/docuchat/generation/answer.py` (`Answer.notes`, `Answerer.__init__`, `retrieve_pinned`, `stream`, `finalize`, `ask` y `build_answerer`);
  - `src/docuchat/api/routes_api.py` (`AskRequest.pinned`, `ask` y `answer_to_dict`);
  - `src/docuchat/api/routes_web.py` (solo `index`, que pasa `documents` a la plantilla);
  - `src/docuchat/cli.py` (opción `--pin` en `ask` y los avisos).
- copiar tal cual desde `tasks/assets/150/`: `templates/index.html`, `static/app.js` y `static/style.css`
- modificar (solo el cambio autorizado): `tests/api/test_evidence.py` y `tests/api/test_indexed.py`
- crear: `tests/generation/test_pinned.py` y `tests/api/test_pinned_api.py`

## Interfaz
```python
# config.py, después de context_max_chars
pinned_max_chars: int = Field(default=24000, gt=0)  # tope del contexto con documentos anclados

# generation/pinned.py
@dataclass(frozen=True)
class PinnedContext:
    results: list[SearchResult]   # una página por bloque, ranks desde 1
    notes: list[str]              # avisos: no encontrado, no se pudo leer, sin texto, no cabe

def load_pinned(root: Path, sources: Sequence[str], max_chars: int) -> PinnedContext: ...

# generation/answer.py
@dataclass(frozen=True)
class Answer:
    ...                                                  # los 6 campos de ahora
    notes: list[str] = field(default_factory=list)       # último

class Answerer:
    def __init__(self, retriever, chat, *, top_k, context_max_chars,
                 documents_dir: Path | None = None, pinned_max_chars: int = 24000) -> None: ...
    def retrieve_pinned(self, question: str, pinned: Sequence[str]) -> tuple[list[SearchResult], list[str]]: ...
    def finalize(self, question, text, context, notes: Sequence[str] = ()) -> Answer: ...
    def ask(self, question, on_token=None, pinned: Sequence[str] = ()) -> Answer: ...

# routes_api.py
class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int | None = Field(default=None, gt=0)
    pinned: list[str] = Field(default_factory=list, max_length=10)
```

## Comportamiento
1. `load_pinned(root, sources, max_chars)` recorre `sources` sin repetir y en orden. Para cada uno:
   - la ruta se resuelve dentro de `root` con las mismas reglas que `/files`: sin salir de `root`, archivo existente y formato soportado. Si no cumple → aviso `«x» no se encuentra en la carpeta de documentos.`;
   - `load_document` lanza una excepción → `«x» no se pudo leer: <Tipo>.`;
   - no hay páginas con texto → `«x» no tiene texto.`;
   - cada página con texto es un `SearchResult` con `Chunk(chunk_id=make_chunk_id(source, page, 0), position=0, heading=page.heading, text=page.text)` y `score=0.0`;
   - el documento entra solo si el contexto **acumulado** (`"\n\n".join(format_block(i, r))` sobre todo lo admitido más sus páginas) cabe en `max_chars`. Si no cabe → `«x» no cabe entero en el contexto (N caracteres; máximo M).`, con N el tamaño de ese documento solo, y se pasa al siguiente.
   - Al final, los `rank` se renumeran desde 1.
2. `retrieve_pinned(question, pinned)`:
   - `pinned` vacío → `(self.retrieve(question), [])`, exactamente como ahora;
   - `documents_dir is None` → la búsqueda normal y el aviso `No hay carpeta de documentos: se usa la búsqueda normal.`;
   - si entra al menos un documento → `(results, notes)`, sin llamar al retriever;
   - si no entra ninguno → `(self.retrieve(question), notes + ["Se usa la búsqueda normal."])`.
3. `stream` construye el contexto con `max(context_max_chars, pinned_max_chars)`. `retrieve` ya recorta la búsqueda normal a `context_max_chars`, así que sin anclar no cambia nada.
4. `ask(question, on_token, pinned)` usa `retrieve_pinned` y pasa los avisos a `finalize`. `build_answerer` pasa `documents_dir=settings.documents_dir` y `pinned_max_chars=settings.pinned_max_chars`.
5. `POST /api/ask`: `context, notes = answerer.retrieve_pinned(body.question, body.pinned)` y `finalize(..., notes=notes)`. El evento `done` añade `"notes": answer.notes`.
6. Web (asset 150):
   - un `<select id="pin">` con "la búsqueda en todos los documentos" y una opción "el documento completo: X" por cada documento indexado;
   - si se elige un documento, `app.js` manda `pinned: [x]`;
   - los avisos se muestran en `#warning`, junto a las citas descartadas.

   La ruta `index` pasa `documents` (los `source` del registro, ordenados).
7. CLI:
   - `docuchat ask "…" --pin contrato.pdf`, repetible;
   - cada aviso se escribe en stderr como `Aviso: …` justo después de la respuesta, también si la respuesta es "no lo sé";
   - la llamada a `build_answerer` no cambia, porque los tests la parchean con `lambda s, retriever, top_k`.

## Cambio autorizado en tests existentes
`tests/api/test_evidence.py` y `tests/api/test_indexed.py`: las copias exactas de `index.html`, `app.js` y `style.css` se comprueban contra `tasks/assets/150/` en lugar de `140/`.

## Tests obligatorios
`tests/generation/test_pinned.py`. Copia `samples/` a `tmp_path / "docs"`.
1. `test_carga_por_paginas`: `contrato_servicios.pdf` → una página por bloque, con páginas `[1, 2, 3, 4]` y textos iguales a los de `load_document`. `notes == []` y los ranks son `[1, 2, 3, 4]`.
2. `test_no_cabe`: con `max_chars=100` → `results == []` y un aviso que contiene `"no cabe entero"`.
3. `test_no_encontrado`: `["nope.pdf", "../fuera.txt"]` → 2 avisos `"no se encuentra"`.
4. `test_acumulado`: con `max_chars` igual al tamaño exacto del contrato, `["contrato_servicios.pdf", "manual_cafetera.pdf"]` admite el contrato y avisa de que el manual no cabe.
5. `test_sin_repetir`: `["contrato_servicios.pdf"] * 2` → 4 bloques (el contrato tiene 4 páginas con texto).
6. `test_answerer_anclado`: con un retriever falso que cuenta llamadas y `context_max_chars=500`:
   - `ask("q", pinned=["contrato_servicios.pdf"])` no llama al retriever;
   - el mensaje del usuario contiene `"[3] contrato_servicios.pdf, p. 3"` (prueba que `stream` usa `pinned_max_chars`);
   - una respuesta `"Dato [2]."` resuelve a `Source(2, "contrato_servicios.pdf", 2)`;
   - `notes == []`.
7. `test_answerer_no_cabe`: con `pinned_max_chars=100`, el retriever se llama 1 vez y `notes[-1] == "Se usa la búsqueda normal."`.
8. `test_answerer_sin_carpeta`: con `documents_dir=None` y `pinned=["x"]` → la búsqueda normal y el aviso de "No hay carpeta de documentos".
9. `test_sin_anclar_igual`: con `pinned=()`, `retrieve_pinned` devuelve lo mismo que `retrieve` y `[]`.
10. `test_defaults`: `Settings().pinned_max_chars == 24000` (con el fixture `settings`).

`tests/api/test_pinned_api.py` (fixtures de `tests/api/conftest.py`):
11. `test_ask_anclado`: con `ingested`, `POST /api/ask {"question": "q", "pinned": ["contrato_servicios.pdf"]}` → `done.sources[0]` es `contrato_servicios.pdf`, p. 1 (FakeChat responde `"Dato [1]."`), y `done.notes == []`.
12. `test_ask_anclado_inexistente`: `pinned: ["nope.pdf"]` → `done.notes` contiene `"no se encuentra"` y `"Se usa la búsqueda normal."`.
13. `test_ask_sin_anclar_notes_vacio`: sin `pinned` → `done.notes == []`.
14. `test_index_selector`: con `ingested`, `GET /` contiene `id="pin"` y `value="contrato_servicios.pdf"`.
15. `test_copias_exactas_150`: `index.html`, `app.js` y `style.css` son idénticos a los de `tasks/assets/150/`.

En `tests/test_cli.py` no se toca nada. Hay un test nuevo en `tests/test_cli_pin.py`:
16. `test_ask_pin`: con `DOCUCHAT_DOCUMENTS_DIR=samples`, tras ingerir y con un FakeChat que responde `"Dato [2]."`, `ask "q" --pin contrato_servicios.pdf` → la salida contiene `"[2] contrato_servicios.pdf, p. 2"`. Con `--pin nope.pdf`, contiene `"Aviso: «nope.pdf» no se encuentra"`.

## Aceptación
- [ ] `uv run pytest -q tests/generation/test_pinned.py tests/api/test_pinned_api.py tests/test_cli_pin.py` → 16 passed
- [ ] `uv run pytest -q` pasa entero (700 + 16 = 716)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores; ningún archivo de `src/` llega a 300 líneas
- [ ] En el navegador: elegir "el documento completo: contrato_servicios.pdf", preguntar y comprobar que las citas apuntan a sus páginas y que el panel de evidencia muestra la página entera.

## Fuera de alcance
No hay anclado automático de documentos pequeños (queda para la medición H10) ni anclado de varios documentos desde la web (la API y la CLI sí lo admiten). El prompt no cambia.
