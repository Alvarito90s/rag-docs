# 102 · El indexador escribe en FTS (con migración sin recalcular embeddings)
Fase: 10 · Depende de: 101

## Objetivo
El `Indexer` mantiene el índice FTS de la spec 100 a la vez que Chroma: añade, actualiza y borra en los dos. `reset_index` también vacía FTS.

Un índice de la v1.0.1 tiene Chroma y registro, pero no FTS. Con `sync_fts`, el indexador rellena FTS con los chunks que **ya están en Chroma**, sin volver a llamar al embedder. Así, la primera ingesta tras actualizar no recalcula nada.

El buscador todavía no lee FTS: lo hace en la 103, que también llama a `sync_fts` al construirse.

## Archivos
- modificar: `src/docuchat/index/indexer.py` (`IndexStats`, `Indexer.__init__`, `Indexer.index_folder`, `build_indexer`, `reset_index` y la función nueva `sync_fts`)
- crear: `tests/index/test_indexer_fts.py`

## Interfaz
```python
from docuchat.index.fts import FtsIndex


@dataclass(frozen=True)
class IndexStats:
    ...                                    # los 6 campos de ahora, sin cambios
    fts_synced: list[str] = field(default_factory=list)   # último campo


def sync_fts(store: VectorStore, fts: FtsIndex) -> list[str]:
    """Deja en FTS las mismas fuentes que en Chroma; devuelve las rellenadas (orden alfabético)."""


class Indexer:
    def __init__(
        self,
        store: VectorStore,
        registry: Registry,
        embedder: Embedder,
        chunk_size: int,
        chunk_overlap: int,
        fts: FtsIndex | None = None,      # nuevo, último; None = como ahora
    ) -> None: ...
```
`build_indexer(settings, embedder=None)` y `reset_index(settings)` mantienen su firma.

## Comportamiento
1. `sync_fts(store, fts)`:
   - `en_chroma = store.sources()`, `en_fts = fts.sources()`.
   - Cada fuente de `en_fts - en_chroma` (orden alfabético) → `fts.delete_source(fuente)`. Son restos de un fallo anterior.
   - `faltan = sorted(en_chroma - en_fts)`. Si no está vacía: `fts.add([c for c in store.all_chunks() if c.source in set(faltan)])`. `all_chunks()` ya viene ordenado por (source, page, position). Una sola llamada a `all_chunks`, y ninguna si no falta nada.
   - Devuelve `faltan`.
   - Sincroniza **por fuente**: no compara chunk a chunk.
2. `index_folder`, con `self._fts` no `None` (si es `None`, todo exactamente como ahora):
   - Al principio, antes de `present = self._store.sources()`: `synced = sync_fts(self._store, self._fts)`. Así, la condición actual de "sin cambios" (registro + Chroma) también garantiza que la fuente está en FTS, sin tocar esa condición.
   - Al guardar una fuente, en el paso e): después de `self._store.add(...)`, `self._fts.delete_source(source)` y `self._fts.add(chunks)`. Si el embedder falla, la excepción sale antes de tocar nada, como ahora, y FTS conserva la versión anterior.
   - Al borrar fuentes eliminadas: `self._fts.delete_source(source)` junto a `self._store.delete_source(source)`.
   - `IndexStats(..., fts_synced=synced)`. Sin FTS, `fts_synced=[]`.
3. `build_indexer`: crea `FtsIndex(settings.fts_path)` y lo pasa como `fts=`.
4. `reset_index`: además de lo de ahora, `FtsIndex(settings.fts_path).clear()`. Si la carpeta no existe, `FtsIndex` la crea, y `test_14_reset_index_carpeta_vacia` sigue pasando.
5. `cli_format.stats_line` y la API no cambian: `fts_synced` no se muestra todavía.

## Tests obligatorios
`tests/index/test_indexer_fts.py`. NO cambies los valores esperados. Copia de `tests/index/test_indexer.py` el `FakeEmbedder` y el fixture `docs` (no los importes de otro test). `a.md` produce 2 chunks y `b.txt` 1 (`"b.txt#p1#c0"`, texto `"Notas de la reunión."`).
```python
@pytest.fixture()
def parts(tmp_path: Path) -> Iterator[tuple[VectorStore, Registry, FtsIndex]]:
    store = VectorStore(tmp_path / "chroma", "chunks", "fake")
    registry = Registry(tmp_path / "r.sqlite3")
    fts = FtsIndex(tmp_path / "fts.sqlite3")
    yield store, registry, fts
    registry.close()

def make(parts, embedder: FakeEmbedder | None = None, *, with_fts: bool = True) -> Indexer:
    store, registry, fts = parts
    return Indexer(store, registry, embedder or FakeEmbedder(), 800, 120,
                   fts=fts if with_fts else None)

def ids(fts: FtsIndex, query: str) -> list[str]:
    return [i for i, _ in fts.search(query, 10)]
```
1. `test_primera_pasada`: `make(parts).index_folder(docs)` → `fts.count() == 3`, `fts.sources() == {"a.md", "b.txt"}`, `ids(fts, "reunión") == ["b.txt#p1#c0"]` y `stats.fts_synced == []`.
2. `test_actualizacion`: tras la primera pasada, `b.txt` pasa a `"Acta del comité.\n"`. En la segunda: `ids(fts, "reunion") == []`, `ids(fts, "comite") == ["b.txt#p1#c0"]` y `fts.count() == 3`.
3. `test_borrado`: tras la primera pasada se borra `a.md`. En la segunda: `fts.sources() == {"b.txt"}` y `fts.count() == 1`.
4. `test_migracion_sin_embeddings`:
   - Primera pasada con `make(parts, with_fts=False)`: es el índice de la v1.0.1. `fts.count() == 0`.
   - Segunda pasada con `emb = FakeEmbedder()` y `make(parts, emb)`:
     - `stats.fts_synced == ["a.md", "b.txt"]`;
     - `stats.unchanged == ["a.md", "b.txt"]`;
     - `emb.calls == []`;
     - `fts.count() == 3`.
   - Tercera pasada: `fts_synced == []`.
5. `test_sobrante_en_fts`: tras la primera pasada, `fts.add([Chunk(chunk_id="zzz.md#p1#c0", source="zzz.md", doc_sha256="a" * 64, page=1, position=0, text="fantasma")])`. En la segunda pasada: `"zzz.md" not in fts.sources()`, `ids(fts, "fantasma") == []` y `stats.fts_synced == []`.
6. `test_reparacion_chroma`: tras la primera pasada, `store.delete_source("a.md")` (FTS conserva `a.md`). En la segunda: `stats.updated == ["a.md"]`, `fts.count() == 3` y `fts.sources() == {"a.md", "b.txt"}`, sin chunks duplicados.
7. `test_fallo_embedder_conserva_fts`:
   - Primera pasada correcta.
   - `b.txt` pasa a `"Notas cambiadas.\n"`.
   - Segunda pasada con `FakeEmbedder(fail_on="Notas")` → `pytest.raises(APIConnectionError)`.
   - Después, `ids(fts, "reunion") == ["b.txt#p1#c0"]` y `ids(fts, "cambiadas") == []`.
8. `test_sync_fts_directo`: con `store.add` de 2 chunks de `"x.md"` y 1 de `"y.md"` (embeddings `[[1.0, 0.0, 0.5]] * n`) y FTS vacío, `sync_fts(store, fts) == ["x.md", "y.md"]` y `fts.count() == 3`. Una segunda llamada devuelve `[]`.
9. `test_build_indexer_y_reset` (fixture `settings` de `tests/conftest.py`; `docs` en `tmp_path / "docs2"` con los mismos 2 archivos):
   - Con `build_indexer(settings, embedder=FakeEmbedder())`, `index_folder` y `close`: `FtsIndex(settings.fts_path).count() == 3`.
   - Tras `reset_index(settings)`: `FtsIndex(settings.fts_path).count() == 0`.

Además, **todos** los tests actuales siguen pasando sin tocarlos, en especial los 16 de `tests/index/test_indexer.py` (construyen `Indexer` sin `fts`) y `tests/test_cli.py::test_*stats_line*`.

## Aceptación
- [ ] `uv run pytest -q tests/index/test_indexer_fts.py` → 9 passed
- [ ] `uv run pytest -q` pasa entero (645 + 9 = 654)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `wc -l src/docuchat/index/indexer.py` → menos de 300
- [ ] `git diff --stat src/` solo muestra `indexer.py`

## Fuera de alcance
No toques el buscador (103), la CLI ni la API. No borres `bm25.py`. No compares FTS y Chroma chunk a chunk: la sincronización es por fuente.
