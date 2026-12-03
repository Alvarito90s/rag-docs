# 113 · Contexto de metadatos, sin LLM y activo por defecto
Fase: 11 · Depende de: 112-b

## Objetivo
La puerta H5 midió tres formas de dar contexto a cada chunk. Las cifras son de la eval v2: búsqueda híbrida con rerank, chunk 800 y 70 preguntas con respuesta.

| Variante | Llamadas al LLM | Ingesta extra | Hit@1 | Implícitas | Regresiones |
|---|---:|---:|---:|---:|---:|
| Sin contexto | 0 | 0 s | 0.771 | 0.2 | — |
| **Metadatos** (esta spec) | **0** | **0 s** | **0.929** | **1.0** | **2** |
| Una llamada por documento | 15 | 7.5 s | 0.886 | 0.9 | 3 |
| Una llamada por chunk (111–112) | 73 | 90–99 s | 0.900–0.914 | 1.0 | 3 |

El contexto de metadatos es gratis y es el mejor de los cuatro: «Documento «nombre_del_archivo». Primera frase del documento.». La trampa de las preguntas implícitas está en que la página no nombra el modelo, y el nombre del documento ya lo resuelve. En la eval v1 también mejora: Hit@1 híbrido con rerank pasa de 0.969 a 1.000.

**Decisión de H5: el contexto de metadatos va activo por defecto.** El contexto con LLM (111–112) sigue disponible con `DOCUCHAT_CONTEXTUAL_ENABLED=true` y, si está activo, **sustituye** al de metadatos. La variante por documento no se implementa: es más cara y peor que la de metadatos.

## Archivos
- modificar: `src/docuchat/config.py` (tres campos nuevos)
- modificar: `src/docuchat/index/contextualizer.py` (`ChunkContextualizer`, `first_sentence`, `MetaContextualizer` y `make_meta_contextualizer`)
- modificar: `src/docuchat/index/indexer.py` (tipo del parámetro `contextualizer` y `build_indexer`)
- modificar: `src/docuchat/evaluation/variants.py` (solo una entrada nueva en `VARIANTS`)
- modificar: `tests/conftest.py` (solo un fixture `autouse` nuevo)
- crear: `tests/index/test_meta_context.py`

## Interfaz
`config.py`, en la sección del retrieval contextual. Cambia el comentario de la sección a `# Retrieval contextual (fase 11): metadatos por defecto; LLM opcional` y añade, antes de `contextual_enabled`:
```python
    contextual_meta_enabled: bool = True  # "Documento «fuente». Primera frase."
    contextual_meta_head_chars: int = Field(default=400, gt=0)  # dónde buscar la primera frase
    contextual_meta_max_chars: int = Field(default=200, gt=0)  # recorte de la primera frase
```
`contextualizer.py`:
```python
class ChunkContextualizer(Protocol):
    """Lo que el Indexer necesita de un contextualizador."""

    @property
    def llm_calls(self) -> int: ...

    def context_for(self, doc: Document, chunk: Chunk) -> str: ...


def first_sentence(text: str, max_chars: int) -> str:
    """Primera frase de text con los espacios normalizados, recortada a max_chars."""


class MetaContextualizer:
    """Contexto sin LLM: nombre del documento y su primera frase."""

    def __init__(self, *, head_chars: int, max_chars: int) -> None: ...

    @property
    def llm_calls(self) -> int:
        """Siempre 0."""

    def context_for(self, doc: Document, chunk: Chunk) -> str: ...


def make_meta_contextualizer(settings: Settings) -> MetaContextualizer: ...
```
`variants.py`, nueva entrada después de `"base"`:
```python
    "sin_contexto": {"contextual_meta_enabled": False},
```
`tests/conftest.py`, junto a `_sin_contextualizador_real`:
```python
@pytest.fixture(autouse=True)
def _sin_contexto_de_metadatos(monkeypatch: pytest.MonkeyPatch) -> None:
    """Los tests existentes se escribieron sin contexto; los de metadatos lo crean a mano."""
    monkeypatch.setattr("docuchat.index.indexer.make_meta_contextualizer", lambda settings: None)
```

## Comportamiento
1. `first_sentence(text, max_chars)`:
   - `t = " ".join(text.split())`;
   - `primera = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0]`;
   - devuelve `primera[:max_chars].rstrip()`.

   Con `text` vacío o solo espacios devuelve `""`.
2. `MetaContextualizer.context_for(doc, chunk)`:
   - `frase = first_sentence(document_head(doc, head_chars), max_chars)`;
   - devuelve `f"Documento «{doc.source}». {frase}"`, o `f"Documento «{doc.source}»."` si `frase == ""`.

   No depende del chunk: todos los chunks de un documento reciben el mismo contexto. `llm_calls` vale siempre `0`.
3. `make_meta_contextualizer(settings)`: `MetaContextualizer(head_chars=settings.contextual_meta_head_chars, max_chars=settings.contextual_meta_max_chars)`.
4. `Indexer.__init__`: el parámetro pasa a ser `contextualizer: ChunkContextualizer | None = None`. `Contextualizer` (111) ya cumple el protocolo sin cambios. El resto del `Indexer` no cambia.
5. `build_indexer`:
   ```python
   contextualizer: ChunkContextualizer | None
   if settings.contextual_enabled:
       contextualizer = make_contextualizer(settings)
   elif settings.contextual_meta_enabled:
       contextualizer = make_meta_contextualizer(settings)
   else:
       contextualizer = None
   ```
   `make_meta_contextualizer` se importa **en el módulo** `indexer.py`, igual que `make_contextualizer`, para que el fixture de `conftest.py` lo parchee.
6. Un índice creado antes de esta spec no tiene contexto en los documentos que no han cambiado. Para aplicarlo hay que reindexar con `docuchat ingest --reset`. Anótalo en `docs/STATE.md`, en "Qué falta". La spec 130 lo documenta en el README y el CHANGELOG.

## Tests obligatorios
`tests/index/test_meta_context.py`. NO cambies los valores esperados. Copia de `tests/index/test_indexer.py` `FakeEmbedder` y el fixture `docs`, y de `tests/index/test_contextualizer.py` `DOC` y `CHUNK`.
1. `test_first_sentence`:
   - `first_sentence("Artículo 1. Objeto del reglamento.", 200) == "Artículo 1."`;
   - `first_sentence("  Acta del\n\ncomité   de dirección", 200) == "Acta del comité de dirección"`;
   - `first_sentence("¿Puedo? Sí.", 200) == "¿Puedo?"`;
   - `first_sentence("abc defgh. Otra.", 4) == "abc"`;
   - `first_sentence("", 200) == ""` y `first_sentence(" \n ", 200) == ""`.
2. `test_context_for`: `MetaContextualizer(head_chars=400, max_chars=200).context_for(DOC, CHUNK) == "Documento «k1.pdf». Manual del hervidor Termia K1."`.
3. `test_head_chars`: con `head_chars=6`, el resultado es `"Documento «k1.pdf». Manual"`.
4. `test_documento_vacio`: con un `Document` igual a `DOC` pero con `pages=(Page(number=1, text="   "),)`, el resultado es `"Documento «k1.pdf»."`.
5. `test_llm_calls`: tras dos llamadas a `context_for`, `llm_calls == 0`.
6. `test_indexer_con_metadatos` (`tmp_path` y `docs`): `Indexer(store, registry, emb, 800, 120, fts=fts, contextualizer=MetaContextualizer(head_chars=400, max_chars=200)).index_folder(docs)`:
   - el embedder recibe `"Documento «b.txt». Notas de la reunión.\n\nNotas de la reunión."` entre sus textos;
   - el chunk de `b.txt` en `store.all_chunks()` tiene `text == "Notas de la reunión."`;
   - `fts.search("documento", 10)` devuelve los ids de todos los chunks;
   - `stats.contexts_generated == 0`.
7. `test_settings` (fixture `settings`): `contextual_meta_enabled is True`, `contextual_meta_head_chars == 400`, `contextual_meta_max_chars == 200` y `contextual_enabled is False`.
8. `test_build_indexer_elige` (fixture `settings`), con `monkeypatch.setattr` sobre `docuchat.index.indexer.make_contextualizer` y `docuchat.index.indexer.make_meta_contextualizer`. Cada uno es un fake que devuelve un objeto distinto y cuenta sus llamadas:
   - valores por defecto → `_contextualizer` es el de metadatos;
   - `contextual_enabled=True` → `_contextualizer` es el del LLM y el de metadatos no se llama;
   - `contextual_meta_enabled=False` → `_contextualizer is None` y no se llama a ninguno.

   Cierra los indexers.
9. `test_conftest_sin_metadatos` (fixture `settings`): sin parchear nada en el test, `build_indexer(settings, embedder=FakeEmbedder())._contextualizer is None`.
10. `test_make_meta_contextualizer` (fixture `settings`): `make_meta_contextualizer(settings.model_copy(update={"contextual_meta_head_chars": 6})).context_for(DOC, CHUNK) == "Documento «k1.pdf». Manual"`.
11. `test_variante_sin_contexto`:
    - `VARIANTS["sin_contexto"] == {"contextual_meta_enabled": False}`;
    - `variant_settings(Settings(), "sin_contexto").contextual_meta_enabled is False`;
    - `variant_settings(Settings(), "base").contextual_meta_enabled is True`.

Además, todos los tests actuales siguen pasando **sin tocar ninguno** (aparte del fixture nuevo de `conftest.py`). En especial: `tests/index/test_indexer_contextual.py`, `tests/index/test_contextualizer.py` y `tests/evaluation/`.

## Aceptación
- [ ] `uv run pytest -q tests/index/test_meta_context.py` → 11 passed
- [ ] `uv run pytest -q` pasa entero (675 + 11 = 686)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `wc -l src/docuchat/index/contextualizer.py src/docuchat/index/indexer.py` → cada uno con menos de 300
- [ ] `git diff tests/` solo muestra el fixture nuevo de `conftest.py` y el test nuevo
- [ ] `reports/113-contexto-metadatos.md` escrito (una spec no está terminada sin su informe)

## Fuera de alcance
No implementes la variante por documento. No cambies el `Contextualizer` con LLM ni su prompt. No regeneres `eval/` ni toques el README (130). No cambies la CLI, la API ni el progreso.
