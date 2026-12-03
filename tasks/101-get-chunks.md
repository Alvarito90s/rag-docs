# 101 · `VectorStore.get_chunks(ids)`
Fase: 10 · Depende de: 100 y 093

## Objetivo
Recuperar chunks concretos de Chroma por id, en el orden pedido. Desde la 103, el buscador obtiene de FTS solo ids y necesita los chunks de esos ids sin cargar la colección entera en memoria (hoy lo hace con `all_chunks()`).

## Archivos
- modificar: `src/docuchat/index/vector_store.py` (solo el método nuevo)
- crear: `tests/index/test_get_chunks.py`

## Interfaz
En `VectorStore`, después de `all_chunks`:
```python
    def get_chunks(self, ids: Sequence[str]) -> list[Chunk]:
        """Los chunks de esos ids, en el orden pedido; los que no existen se omiten."""
```

## Comportamiento
1. `ids` vacío → `[]` **sin llamar a Chroma**: `collection.get(ids=[])` lanza `ValueError`.
2. Quita duplicados conservando la primera aparición (`list(dict.fromkeys(ids))`) antes de llamar: `collection.get` con ids repetidos lanza `DuplicateIDError`.
3. Una sola llamada: `self._collection.get(ids=unicos, include=["documents", "metadatas"])`. Reconstruye cada chunk con `chunk_from_record`, igual que `all_chunks`.
4. Chroma **no** devuelve los resultados en el orden pedido y omite sin error los ids que no existen. Construye un `dict` id → `Chunk` y devuelve `[por_id[i] for i in unicos if i in por_id]`.

## Referencia (comprobado con chromadb 1.5.9 en este entorno)
```python
col.get(ids=["a.md#p1#c3", "nope", "a.md#p1#c0"], include=["documents", "metadatas"])["ids"]
# -> ['a.md#p1#c0', 'a.md#p1#c3']        (orden de inserción, sin 'nope')
col.get(ids=["x", "x"], ...)   # DuplicateIDError
col.get(ids=[], ...)           # ValueError: Expected IDs to be a non-empty list
```

## Tests obligatorios
`tests/index/test_get_chunks.py`. NO cambies los valores esperados.
```python
def mk(source: str, page: int, position: int, text: str) -> Chunk:
    return Chunk(chunk_id=make_chunk_id(source, page, position), source=source,
                 doc_sha256="a" * 64, page=page, position=position, text=text,
                 heading="H" if position == 2 else None)

CHUNKS = [mk("a.md", 1, i, f"texto {i}") for i in range(5)]

@pytest.fixture()
def store(tmp_path: Path) -> VectorStore:
    vs = VectorStore(tmp_path / "chroma", "chunks", "fake")
    vs.add(CHUNKS, [[1.0, 0.0, float(i)] for i in range(5)])
    return vs
```
1. `test_orden_pedido`: `[c.chunk_id for c in store.get_chunks(["a.md#p1#c3", "a.md#p1#c0", "a.md#p1#c4"])] == ["a.md#p1#c3", "a.md#p1#c0", "a.md#p1#c4"]`.
2. `test_chunk_completo`: `store.get_chunks(["a.md#p1#c2"]) == [CHUNKS[2]]` (igualdad del dataclass: texto, página, posición y `heading="H"`).
3. `test_omite_inexistentes`: `get_chunks(["nope", "a.md#p1#c1", "otro"])` → ids `["a.md#p1#c1"]`.
4. `test_duplicados`: `get_chunks(["a.md#p1#c1", "a.md#p1#c1", "a.md#p1#c0"])` → ids `["a.md#p1#c1", "a.md#p1#c0"]` sin excepción.
5. `test_vacio`: `get_chunks([]) == []`, y también en un `VectorStore` nuevo y vacío.
6. `test_sin_coincidencias`: `get_chunks(["nope"]) == []`.

Además, todos los tests actuales siguen pasando sin tocarlos.

## Aceptación
- [ ] `uv run pytest -q tests/index/test_get_chunks.py` → 6 passed
- [ ] `uv run pytest -q` pasa entero (639 + 6 = 645)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `git diff --stat src/` solo muestra `vector_store.py`

## Fuera de alcance
No toques el buscador ni borres `all_chunks` (la usan los tests y la migración de la 102).
