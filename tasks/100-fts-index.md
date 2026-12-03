# 100 · Índice léxico persistente con SQLite FTS5
Fase: 10 · Depende de: 092

## Objetivo
Un índice léxico en disco con SQLite FTS5 que sustituirá al `Bm25Index` en memoria. Esta spec solo crea el índice y su ruta en `Settings`: nadie lo usa todavía. El indexador empieza a escribir en él en la 102 y el buscador lo lee desde la 103.

FTS5 viene con la `sqlite3` de la biblioteca estándar (SQLite 3.53.1 en este entorno). No añadas dependencias.

## Archivos
- crear: `src/docuchat/index/fts.py`
- modificar: `src/docuchat/index/bm25.py` (solo: borrar `tokenize` y sus imports `re`/`unicodedata`, e importarla de `fts.py`)
- modificar: `src/docuchat/config.py` (solo la propiedad `fts_path`)
- crear: `tests/index/test_fts.py`

## Interfaz
`config.py`, después de `registry_path`:
```python
    @property
    def fts_path(self) -> Path:
        """Archivo SQLite del índice léxico (FTS5)."""
        return self.data_dir / "fts.sqlite3"
```

`fts.py`:
```python
def tokenize(text: str) -> list[str]:
    """Minúsculas, sin tildes, palabras alfanuméricas (\\w+).

    'Garantía SKU-4471' -> ['garantia', 'sku', '4471'].
    """


def match_expression(query: str) -> str:
    """Consulta FTS5: los tokens de query entre comillas dobles, unidos por ' OR '.

    'Garantía E-17' -> '"garantia" OR "e" OR "17"'. Sin tokens -> ''.
    """


class FtsIndex:
    """Índice léxico de chunks en SQLite FTS5 (puntuación BM25)."""

    def __init__(self, path: Path) -> None:
        """Crea la carpeta padre y la tabla si no existen."""

    def add(self, chunks: Sequence[Chunk]) -> None: ...
    def delete_source(self, source: str) -> None: ...
    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        """Hasta k (chunk_id, score), de mayor a menor score."""
    def count(self) -> int: ...
    def sources(self) -> set[str]: ...
    def clear(self) -> None: ...
```

## Comportamiento
1. `tokenize` se **mueve** sin cambios desde `bm25.py` (NFKD, quitar marcas combinantes, `lower()`, `re.findall(r"\w+", ...)`). `bm25.py` hace `from docuchat.index.fts import tokenize` y sigue funcionando igual hasta que la 103 lo borre. `tests/index/test_bm25.py` no se toca y sigue pasando.
2. Tabla (una sola, llamada `chunks`):
   ```sql
   CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(
       chunk_id UNINDEXED, source UNINDEXED, text,
       tokenize = "unicode61 tokenchars '_'")
   ```
   `tokenchars '_'` hace falta porque `\w` incluye el guion bajo: así `snake_case` es un solo token, igual que con `tokenize`.
3. `add(chunks)`: lista vacía → no hace nada. Si no, un `executemany` con `INSERT INTO chunks (chunk_id, source, text) VALUES (?, ?, ?)` y, como texto, `" ".join(tokenize(chunk.text))`. Se guarda **ya tokenizado** para que los tokens sean idénticos a los de `rank-bm25`. No comprueba duplicados: quien llama borra antes la fuente (como con Chroma).
4. `search(query, k)`:
   - `k <= 0` o `match_expression(query) == ""` → `[]`, sin abrir la base.
   - Consulta:
     ```sql
     SELECT chunk_id, bm25(chunks) FROM chunks WHERE chunks MATCH ?
     ORDER BY bm25(chunks), rowid LIMIT ?
     ```
     con `(match_expression(query), k)`. `bm25()` de FTS5 es **negativo** (más negativo = mejor), por eso se ordena ascendente y se devuelve `score = -bm25`. A igual puntuación manda el orden de inserción (`rowid`), como en `Bm25Index`.
   - Las comillas dobles evitan que la consulta del usuario se interprete como sintaxis FTS (`NEAR`, `*`, `AND`…). Los tokens de `tokenize` nunca contienen comillas.
5. `delete_source(source)`: `DELETE FROM chunks WHERE source = ?`. `count()`: `SELECT count(*)`. `sources()`: `SELECT DISTINCT source`. `clear()`: `DELETE FROM chunks`.
6. **Una conexión por operación**, abierta y cerrada dentro de cada método. La API indexa en un hilo y busca en otro, y una conexión de `sqlite3` no se comparte entre hilos. Patrón comprobado:
   ```python
   from contextlib import closing, contextmanager

   @contextmanager
   def _connect(self) -> Iterator[sqlite3.Connection]:
       with closing(sqlite3.connect(self._path)) as conn, conn:
           yield conn  # `with conn` hace commit al salir (o rollback si hay excepción)
   ```
   `with conn` solo no cierra la conexión: hace falta `closing`.

## Referencia (comprobado en este entorno con un prototipo)
- FTS5 calcula la idf como `log((N - n + 0.5) / (n + 0.5))` y la deja en ~0 cuando el término aparece en la mitad de los chunks o más. `rank-bm25` usa un suelo de 0.25 × la idf media. Por eso las puntuaciones de términos muy comunes ("el", "de") difieren y algunas valen `0.0` o casi. No es un error: se mide en la puerta H4.
- Con las 4 frases de los tests, `garantia` puntúa 0.8473 en los dos índices; `E-17`, 1.6122 (FTS5) frente a 1.6044 (`rank-bm25`).

## Tests obligatorios
`tests/index/test_fts.py`. NO cambies los valores esperados.
```python
TEXTS = [
    "El proveedor ofrece una garantía de dos años.",
    "El depósito de agua tiene 1,8 litros.",
    "El código de error E-17 indica depósito vacío.",
    "Referencia interna SKU-4471-B del filtro.",
]
SOURCES = ["a.md", "b.md", "c.md", "d.md"]

def mk(source: str, page: int, position: int, text: str) -> Chunk:
    return Chunk(chunk_id=make_chunk_id(source, page, position), source=source,
                 doc_sha256="a" * 64, page=page, position=position, text=text)

CHUNKS = [mk(s, 1, 0, t) for s, t in zip(SOURCES, TEXTS, strict=True)]

@pytest.fixture()
def fts(tmp_path: Path) -> FtsIndex:
    f = FtsIndex(tmp_path / "sub" / "fts.sqlite3")   # "sub" no existe: lo crea __init__
    f.add(CHUNKS)
    return f
```
1. `test_tokenize`:
   - `tokenize("Garantía de DOS años, SKU-4471-B!") == ["garantia", "de", "dos", "anos", "sku", "4471", "b"]`;
   - `tokenize("¿Qué pasa?") == ["que", "pasa"]`, `tokenize("") == []`;
   - `tokenize("snake_case x²") == ["snake_case", "x2"]`.
2. `test_match_expression`:
   - `match_expression("Garantía E-17") == '"garantia" OR "e" OR "17"'`;
   - `match_expression('NEAR(" OR *') == '"near" OR "or"'`;
   - `match_expression("¿?") == ""`.
3. `test_garantia`: `fts.search("Garantía", 5)` → ids `["a.md#p1#c0"]` y score `pytest.approx(0.8473, abs=1e-3)`.
4. `test_codigos`: `search("E-17", 5)[0]` es `"c.md#p1#c0"` con score `approx(1.6122, abs=1e-3)`; `search("sku 4471", 5)` → ids `["d.md#p1#c0"]`.
5. `test_orden_y_k`:
   - `search("deposito", 5)` → ids `["b.md#p1#c0", "c.md#p1#c0"]`;
   - `search("el de", 5)` → ids `["a.md#p1#c0", "b.md#p1#c0", "c.md#p1#c0"]`;
   - `search("el de", 1)` → ids `["a.md#p1#c0"]`.
6. `test_sin_resultados`: `[]` para `search("xyz", 5)`, `search("", 5)`, `search("¿?", 5)`, `search("garantia", 0)` y `search('NEAR(" OR *', 5)` (este último no lanza excepción).
7. `test_snake_case` (índice nuevo en `tmp_path / "f.sqlite3"`): con `mk("e.md", 1, 0, "Usa la variable snake_case aquí.")`, `search("snake_case", 5)` → ids `["e.md#p1#c0"]` y `search("snake", 5) == []`.
8. `test_count_sources_delete_clear`:
   - `count() == 4` y `sources() == set(SOURCES)`;
   - tras `delete_source("a.md")`: `count() == 3` y `search("garantia", 5) == []`;
   - `add([])` no cambia `count()`;
   - tras `clear()`: `count() == 0` y `sources() == set()`.
9. `test_persistencia`: un `FtsIndex` nuevo sobre la misma ruta tiene `count() == 4` y `search("garantia", 5)[0][0] == "a.md#p1#c0"`.
10. `test_otro_hilo`: `search("garantia", 5)` ejecutado dentro de un `threading.Thread` devuelve `"a.md#p1#c0"` en primera posición (sin `ProgrammingError` por usar la conexión en otro hilo).
11. `test_fts_path`: `Settings(data_dir=tmp_path).fts_path == tmp_path / "fts.sqlite3"` (con el fixture de limpieza de `DOCUCHAT_*` y `chdir` habitual).

Además, todos los tests actuales siguen pasando sin tocarlos (en especial `tests/index/test_bm25.py`).

## Aceptación
- [ ] `uv run pytest -q tests/index/test_fts.py` → 11 passed
- [ ] `uv run pytest -q` pasa entero (624 + 11 = 635)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `grep -n "def tokenize" src/docuchat/index/` → solo en `fts.py`
- [ ] `git diff --stat` solo muestra `fts.py`, `bm25.py`, `config.py`, el test nuevo, `docs/STATE.md` y el informe

## Fuera de alcance
No toques el indexador (102) ni el buscador (103). No borres `bm25.py` ni `rank-bm25`. No uses `content=` ni tablas externas de FTS5: una sola tabla con el texto tokenizado.
