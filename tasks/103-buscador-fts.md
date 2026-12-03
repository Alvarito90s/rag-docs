# 103 · El buscador usa FTS y se retira `rank-bm25`
Fase: 10 · Depende de: 102

## Objetivo
El `Searcher` deja de cargar todos los chunks en memoria para construir un `Bm25Index`. A partir de ahora:
- la parte léxica sale de `FtsIndex.search` (spec 100);
- los chunks que solo aparecen en FTS se piden a Chroma con `get_chunks` (spec 101);
- `build_searcher` sincroniza FTS con Chroma al construirse (`sync_fts`, spec 102). Así, un índice de la v1.0.1 funciona aunque no se haya vuelto a ingerir nada.

Después se borran `bm25.py`, sus tests y la dependencia `rank-bm25`.

Las puntuaciones de FTS5 no son idénticas a las de `rank-bm25` (ver la spec 100). Por eso cambian algunos valores esperados de los tests. **El cerebro los ha calculado y autoriza exactamente los cambios de la sección "Cambios autorizados en tests existentes"; ninguno más.** Si otro test falla, para y explícalo en "Bloqueos".

## Archivos
- modificar: `src/docuchat/retrieval/searcher.py` (`Searcher` y `build_searcher`)
- borrar: `src/docuchat/index/bm25.py` y `tests/index/test_bm25.py` (sus casos de tokenización ya están en `tests/index/test_fts.py`)
- modificar: `pyproject.toml` y `uv.lock` (solo con `uv remove rank-bm25`, más quitar `"rank_bm25.*"` de la lista `module = [...]` de mypy en `pyproject.toml`)
- modificar (solo lo autorizado abajo): `tests/retrieval/test_searcher.py`, `tests/retrieval/test_rerank_searcher.py`, `tests/evaluation/test_runner_retrieval.py`, `tests/evaluation/test_report_run.py`, `tests/evaluation/test_variants.py` y `tests/evaluation/test_categories.py`
- crear: `tests/retrieval/test_searcher_fts.py`

## Interfaz
```python
class Searcher:
    """Búsqueda híbrida: Chroma (vectorial) + FTS5 (léxica), fusión RRF y reranker opcional."""

    def __init__(
        self,
        store: VectorStore,
        embedder: Embedder,
        *,
        fts: FtsIndex,                     # nuevo y obligatorio
        candidate_k: int,
        rrf_k: int,
        query_instruction: str,
        reranker: Reranker | None = None,
        rerank_candidates: int = 20,
    ) -> None: ...

    def refresh(self) -> None:
        """No hace nada: Chroma y FTS se leen en cada búsqueda. Se conserva por compatibilidad."""
```
`size()`, `search(query, top_k, mode)` y `build_searcher(settings, embedder=None)` mantienen su firma.

## Comportamiento
1. Desaparecen `self._cache`, el import de `Bm25Index` y cualquier llamada a `all_chunks()` dentro de `searcher.py`.
2. `search(query, top_k, mode)`:
   - a. `query` vacía o `top_k <= 0` → `[]`, como ahora.
   - b. `self._store.count() == 0` → `[]`, sin llamar al embedder ni a FTS. Sustituye al antiguo "si `all_chunks()` está vacío".
   - c. `chunks: dict[str, Chunk] = {}`. En `HYBRID`/`VECTOR`, la consulta vectorial de siempre; sus chunks entran en `chunks`.
   - d. En `HYBRID`/`BM25`: `bm25_ids = [i for i, _ in self._fts.search(query, self._candidate_k)]`.
   - e. `fused = rrf_fuse(rankings, self._rrf_k)`, igual que ahora.
   - f. `faltan = [i for i, _ in fused if i not in chunks]`. Si no está vacía, `chunks.update({c.chunk_id: c for c in self._store.get_chunks(faltan)})`. Es **una** llamada a `get_chunks` por búsqueda, como mucho.
   - g. `ordered = [chunks[i] for i, _ in fused if i in chunks]`. Un id de FTS que ya no está en Chroma (FTS desfasado) se descarta sin error.
   - h. El resto (`drop_adjacent`, mapas de posición, rerank, construcción de `SearchResult`) **no cambia**.
3. `build_searcher`: `fts = FtsIndex(settings.fts_path)`, luego `sync_fts(store, fts)` (importado de `docuchat.index.indexer`) y `Searcher(store, embedder, fts=fts, ...)`.
4. `uv remove rank-bm25`. Después, `grep -rn "rank_bm25\|rank-bm25\|Bm25Index\|index.bm25" src tests pyproject.toml` no encuentra nada.

## Cambios autorizados en tests existentes
Solo estos. No cambies ningún otro valor esperado.

**`tests/retrieval/test_searcher.py`**
- Import: `from docuchat.index.fts import FtsIndex, tokenize` (en vez de `bm25`).
- `setup`: crea `self.fts = FtsIndex(tmp_path / "fts.sqlite3")`, hace `self.fts.add(CORPUS)` y pasa `fts=self.fts` al `Searcher`.
- `test_bm25`: los ids esperados pasan a `["a.pdf#p1#c1", "b.pdf#p3#c0"]`. `bm25_ranks == [1, 3]` y `vector_ranks == [None, None]` no cambian.
- `test_empty_store`: recibe `tmp_path` y usa `VectorStore(tmp_path / "empty_chroma", ...)`, en vez de `Path("data/test_empty_chroma")`, que escribía dentro del repo, y `fts=FtsIndex(tmp_path / "empty_fts.sqlite3")`.
- `test_refresh`, reescrito así. FTS se lee en cada búsqueda, así que ya no hace falta `refresh`:
  ```python
  def test_refresh(self):
      assert len(self.searcher.search("Valladolid", 5, SearchMode.BM25)) == 1
      new_chunk = mk("d.txt", 1, 0, "Valladolid en invierno.")
      self.store.add([new_chunk], [[0.01] * 5])
      self.fts.add([new_chunk])
      ids = {r.chunk.chunk_id for r in self.searcher.search("Valladolid", 5, SearchMode.BM25)}
      assert ids == {"a.pdf#p1#c0", "d.txt#p1#c0"}
      self.searcher.refresh()  # no hace nada
      ids2 = {r.chunk.chunk_id for r in self.searcher.search("Valladolid", 5, SearchMode.BM25)}
      assert ids2 == ids
  ```
- `test_empty_then_filled`: crea `fts = FtsIndex(tmp_path / "fts_empty.sqlite3")`, lo pasa al `Searcher` y, junto a `empty_store.add(...)`, hace `fts.add(CORPUS)`. Las aserciones no cambian.

**`tests/retrieval/test_rerank_searcher.py`**
- Imports: `from docuchat.index.fts import FtsIndex, tokenize` y `from docuchat.index.indexer import sync_fts`.
- Fixture nuevo, debajo de `store`:
  ```python
  @pytest.fixture()
  def fts(tmp_path: Path, store: VectorStore) -> FtsIndex:
      f = FtsIndex(tmp_path / "fts.sqlite3")
      sync_fts(store, f)
      return f
  ```
- `make_searcher(store, fts, reranker=None, rerank_candidates=20)` pasa `fts=fts`. En cada test que llama a `make_searcher`, se añade el parámetro `fts: FtsIndex` y se pasa como segundo argumento. Ninguna aserción cambia: con FTS5, los ids de referencia son los mismos.

**`tests/evaluation/test_runner_retrieval.py`**
- `test_4_bm25_800`: `hit_at_1` pasa de `27 / 32` a `28 / 32`, y `mrr` de `0.9088541666666666` a `0.9203125`. `hit_at_5 == 1.0` y `misses == []` no cambian.
- `test_5_bm25_1200`: `mrr` pasa de `0.9244791666666666` a `0.9229166666666667`. `hit_at_1 == 28 / 32` no cambia.

**`tests/evaluation/test_report_run.py`**
- Línea 206 (`test_5_run_evaluation_skip_llm`): `27 / 32` → `28 / 32`.
- Línea 277 (`test_7_main_skip_llm`): la fila esperada pasa a `"| 800 | bm25 | 26 | 0.875 | 1.000 | 0.920 | — |"`.
- Línea 279: `27 / 32` → `28 / 32`.
- La línea 119 **no** cambia: renderiza un informe con valores fijos.

**`tests/evaluation/test_variants.py`**
- Línea 172 (`test_run_variant`): `27 / 32` → `28 / 32`.
- Líneas 390 y 391 (`test_main_dos_variantes`): `0.844 | 1.000 | 0.909` → `0.875 | 1.000 | 0.920`, en las dos filas.
- Las líneas 210, 221, 230, 231 y 334 **no** cambian: son informes con valores fijos.

**`tests/evaluation/test_categories.py`**
- `test_bm25_v2_por_categoria`: `hit_at_1` pasa de `0.7` a `0.6857142857142857` y `hit_at_5` de `0.8` a `0.8142857142857143`. Por categoría:
  - `parafrasis`: `(10, 0.2, 0.4, approx(0.2933333))`;
  - `implicita`: `(10, 0.1, 0.4, approx(0.2569444))`;
  - `distractor`: `(10, 0.9, 0.9, approx(0.9125))`;
  - `tabla` no cambia.
- `test_bm25_v1_general`: `hit_at_1` pasa de `27 / 32` a `28 / 32` y `mrr` de `0.9088542` a `0.9203125`. `hit_at_5 == 1.0` no cambia.

Todos los valores nuevos los ha calculado el cerebro con FTS5 sobre los mismos índices. Con la misma técnica, los valores actuales de `rank-bm25` se reproducen exactamente.

## Tests obligatorios nuevos
`tests/retrieval/test_searcher_fts.py`. NO cambies los valores esperados. Copia de `tests/retrieval/test_searcher.py` `VOCAB`, `INSTR`, `KeywordEmbedder`, `mk` y `CORPUS`.
```python
@pytest.fixture()
def parts(tmp_path: Path) -> tuple[VectorStore, FtsIndex]:
    store = VectorStore(tmp_path / "chroma", "chunks", "fake")
    store.add(CORPUS, KeywordEmbedder().embed([c.text for c in CORPUS]))
    fts = FtsIndex(tmp_path / "fts.sqlite3")
    fts.add(CORPUS)
    return store, fts

def make(store: VectorStore, fts: FtsIndex, embedder: KeywordEmbedder | None = None) -> Searcher:
    return Searcher(store, embedder or KeywordEmbedder(), fts=fts, candidate_k=20, rrf_k=60,
                    query_instruction=INSTR)
```
1. `test_no_usa_all_chunks`: con `monkeypatch.setattr(store, "all_chunks", explota)` (una función que lanza `AssertionError`), `make(store, fts).search("garantia", 4)` da los ids `["a.pdf#p1#c1", "b.pdf#p3#c0", "c.md#p1#c0"]`, y los modos `VECTOR` y `BM25` tampoco lanzan.
2. `test_bm25_sin_embedder`: `emb = KeywordEmbedder()`. `make(store, fts, emb).search("garantia", 5, SearchMode.BM25)`:
   - ids `["a.pdf#p1#c1", "b.pdf#p3#c0"]`;
   - `results[0].chunk == CORPUS[1]` (chunk completo, leído con `get_chunks`);
   - `emb.calls == []`.
3. `test_fts_desfasado`: `fts.add([mk("z.md", 1, 0, "garantia fantasma")])` (no está en Chroma):
   - `search("fantasma", 5, SearchMode.BM25) == []`;
   - `"z.md#p1#c0"` no aparece en los ids de `search("garantia", 5, SearchMode.BM25)`.
4. `test_store_vacio`: un `VectorStore` vacío con el `fts` lleno de `parts` → `search("garantia", 5) == []` y el embedder no se llama.
5. `test_build_searcher_sincroniza`: borra `DOCUCHAT_*`, `chdir(tmp_path)` y `settings = Settings(data_dir=tmp_path / "d")`.
   - Mete `CORPUS` **solo en Chroma**: `VectorStore(settings.chroma_dir, settings.chroma_collection, settings.embedding_model).add(...)`. Es el índice de la v1.0.1.
   - `s = build_searcher(settings, embedder=KeywordEmbedder())`.
   - Entonces, `FtsIndex(settings.fts_path).count() == 4` y los ids de `s.search("Valladolid", 5, SearchMode.BM25)` son `["a.pdf#p1#c0"]`.

## Aceptación
- [ ] `uv run pytest -q tests/retrieval/test_searcher_fts.py` → 5 passed
- [ ] `uv run pytest -q` pasa entero (654 − 12 de `test_bm25.py` + 5 = 647)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `grep -rn "rank_bm25\|rank-bm25\|Bm25Index\|index.bm25\|all_chunks" src/docuchat/retrieval/ pyproject.toml` → sin resultados
- [ ] `git diff tests/` solo muestra los cambios autorizados de arriba, el test nuevo y el borrado de `test_bm25.py`
- [ ] `ls data/ 2>/dev/null | grep test_empty` no muestra carpetas nuevas tras pasar los tests (borra antes las que haya; son restos del test antiguo)

## Fuera de alcance
- No toques `README.md`/`README.en.md` (el Stack que nombra `rank-bm25` se actualiza en la fase 13) ni `eval/results.md`.
- No cambies la CLI, la API ni `drop_adjacent`.
- El Stack de `AGENTS.md` lo actualiza el humano.
