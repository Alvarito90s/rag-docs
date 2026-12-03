# 112 · Contexto en el indexador y en la evaluación
Fase: 11 · Depende de: 111

## Objetivo
Con `contextual_enabled=True`, el `Indexer` rellena el `context` de cada chunk con el `Contextualizer` (111) **antes** de calcular los embeddings y de escribir en FTS. Gracias a la 110, el contexto entra en el embedding, en FTS y en el reranker, y el texto que se muestra no cambia.

Se añaden dos variantes de evaluación para la puerta H5. El valor por defecto sigue siendo `False`: lo decide el humano en H5.

## Archivos
- modificar: `src/docuchat/index/indexer.py` (`IndexStats`, `Indexer.__init__`, `Indexer.index_folder` y `build_indexer`)
- modificar: `src/docuchat/evaluation/variants.py` (solo dos entradas nuevas en `VARIANTS`)
- modificar: `tests/conftest.py` (solo un fixture `autouse` nuevo)
- crear: `tests/index/test_indexer_contextual.py`

## Interfaz
```python
from docuchat.index.contextualizer import Contextualizer, make_contextualizer


@dataclass(frozen=True)
class IndexStats:
    ...                                  # campos actuales sin cambios, fts_synced incluido
    contexts_generated: int = 0          # último: llamadas al LLM para contextos en esta pasada


class Indexer:
    def __init__(
        self,
        store: VectorStore,
        registry: Registry,
        embedder: Embedder,
        chunk_size: int,
        chunk_overlap: int,
        fts: FtsIndex | None = None,
        contextualizer: Contextualizer | None = None,   # nuevo, último
    ) -> None: ...
```
`variants.py`:
```python
VARIANTS: dict[str, dict[str, object]] = {
    "base": {},
    "rerank": {"rerank_enabled": True},
    "sin_rerank": {"rerank_enabled": False},
    "contextual": {"contextual_enabled": True},
    "contextual_sin_rerank": {"contextual_enabled": True, "rerank_enabled": False},
}
```
`tests/conftest.py`, junto a `_sin_reranker_real`:
```python
@pytest.fixture(autouse=True)
def _sin_contextualizador_real(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regla 3: ningún test llama al LLM para generar contextos; build_indexer recibe None."""
    monkeypatch.setattr("docuchat.index.indexer.make_contextualizer", lambda settings: None)
```

## Comportamiento
1. `index_folder`, paso c), después de `chunk_document`. Si `self._contextualizer` no es `None` y hay chunks:
   ```python
   chunks = [c.model_copy(update={"context": self._contextualizer.context_for(doc, c)}) for c in chunks]
   ```
   Va antes del embedding (paso d). Si el contexto lanza una excepción que no sea `OpenAIError` (la 111 ya convierte esa en `""`), sale como cualquier error de carga: se anota en `errors` y se pasa al siguiente archivo, exactamente como ahora con `load_document`/`chunk_document`. Para eso, la línea va **dentro** del `try` del paso c).
2. Los archivos "sin cambios" no se contextualizan: no se cargan, como ahora.
3. `contexts_generated`: `llm_calls` del contextualizador al terminar menos `llm_calls` al empezar. Es `0` sin contextualizador.
4. `build_indexer`: `contextualizer = make_contextualizer(settings) if settings.contextual_enabled else None`, y se pasa como `contextualizer=`. `make_contextualizer` se importa **en el módulo** `indexer.py`: el fixture de `conftest.py` lo parchea en `docuchat.index.indexer.make_contextualizer`.
5. `reset_index` **no** borra `settings.context_cache_path`. Así, repetir la evaluación o reindexar con `--reset` reutiliza los contextos sin llamar al LLM. No hace falta código: basta con no tocarlo, y un test lo comprueba.
6. Activar `contextual_enabled` en un índice existente **no** contextualiza los documentos que no han cambiado. Para aplicarlo hay que reindexar con `--reset`. Anótalo en `docs/STATE.md`, en "Qué falta"; no lo resuelvas aquí.
7. La CLI, la API y el progreso no cambian. El progreso sigue informando por archivo: si en H5 se activa por defecto, el progreso por chunk será otra spec.

## Tests obligatorios
`tests/index/test_indexer_contextual.py`. NO cambies los valores esperados. Copia de `tests/index/test_indexer.py` `FakeEmbedder` y el fixture `docs`.
```python
class FakeContextualizer:
    def __init__(self) -> None:
        self.calls: list[str] = []

    @property
    def llm_calls(self) -> int:
        return len(self.calls)

    def context_for(self, doc: Document, chunk: Chunk) -> str:
        self.calls.append(chunk.chunk_id)
        return f"Contexto de {doc.source} p{chunk.page}"

@pytest.fixture()
def parts(tmp_path: Path) -> Iterator[tuple[VectorStore, Registry, FtsIndex]]:
    store = VectorStore(tmp_path / "chroma", "chunks", "fake")
    registry = Registry(tmp_path / "r.sqlite3")
    fts = FtsIndex(tmp_path / "fts.sqlite3")
    yield store, registry, fts
    registry.close()

def make(parts, ctx=None, emb=None) -> Indexer:
    store, registry, fts = parts
    return Indexer(store, registry, emb or FakeEmbedder(), 800, 120, fts=fts, contextualizer=ctx)
```
1. `test_rellena_contexto`: tras `make(parts, FakeContextualizer()).index_folder(docs)`, cada chunk de `store.all_chunks()`:
   - tiene `context == f"Contexto de {c.source} p{c.page}"`;
   - su `text` no empieza por `"Contexto"`.
2. `test_embedder_y_fts_ven_el_contexto`:
   - el embedder recibe `"Contexto de b.txt p1\n\nNotas de la reunión."` entre sus textos;
   - `len(fts.search("contexto", 10)) == 3`.
3. `test_stats`: primera pasada → `stats.contexts_generated == 3`. Segunda pasada sin cambios, con el mismo `FakeContextualizer` → `stats.contexts_generated == 0` y `len(ctx.calls) == 3`.
4. `test_sin_contextualizador`: con `ctx=None`, todos los chunks tienen `context == ""` y `stats.contexts_generated == 0`.
5. `test_error_de_contexto_va_a_errors`: un contextualizador cuyo `context_for` lanza `RuntimeError("roto")` solo cuando `doc.source == "b.txt"`:
   - `stats.added == ["a.md"]`;
   - `stats.errors[0][0] == "b.txt"` y `"RuntimeError: roto" in stats.errors[0][1]`.
6. `test_migracion_conserva_contexto`: tras indexar con `FakeContextualizer`, un `FtsIndex` **nuevo** y vacío en `tmp_path / "fts2.sqlite3"` y `sync_fts(store, fts2)` → `len(fts2.search("contexto", 10)) == 3`. Comprueba que el contexto vuelve de Chroma y que FTS lo indexa.
7. `test_build_indexer_contextual` (fixture `settings`): con `monkeypatch.setattr("docuchat.index.indexer.make_contextualizer", fake)`, donde `fake` cuenta las llamadas y devuelve un `FakeContextualizer`:
   - `build_indexer(settings.model_copy(update={"contextual_enabled": True}), embedder=FakeEmbedder())` llama a `fake` 1 vez, y `indexer._contextualizer` es lo que devolvió `fake`;
   - con `contextual_enabled=False` no lo llama.

   Cierra los indexers.
8. `test_conftest_sin_contextualizador_real` (fixture `settings`): sin parchear nada en el test, `build_indexer(settings.model_copy(update={"contextual_enabled": True}), embedder=FakeEmbedder())._contextualizer is None`.
9. `test_reset_no_borra_la_cache` (fixture `settings`): `ContextCache(settings.context_cache_path).put("k", "v")`, luego `reset_index(settings)`, y `ContextCache(settings.context_cache_path).get("k") == "v"`.
10. `test_variantes`:
    - `VARIANTS["contextual"] == {"contextual_enabled": True}`;
    - `VARIANTS["contextual_sin_rerank"] == {"contextual_enabled": True, "rerank_enabled": False}`;
    - `parse_variants("base,contextual,contextual_sin_rerank,sin_rerank")` devuelve esa lista;
    - `variant_settings(Settings(), "contextual").rerank_enabled is True`.

Además, todos los tests actuales siguen pasando sin tocarlos (en especial los de `tests/index/test_indexer.py`, `test_indexer_fts.py` y `tests/evaluation/`).

## Aceptación
- [ ] `uv run pytest -q tests/index/test_indexer_contextual.py` → 10 passed
- [ ] `uv run pytest -q` pasa entero (665 + 10 = 675)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `wc -l src/docuchat/index/indexer.py` → menos de 300
- [ ] `git diff tests/` solo muestra el fixture nuevo de `conftest.py` y el test nuevo

## Fuera de alcance
No actives `contextual_enabled` por defecto (lo decide H5). No cambies la CLI, la API ni el formato del progreso. No regeneres `eval/results.md`.
