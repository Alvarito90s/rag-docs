# 103-b · Informes de 093 y 100–103, y STATE.md de la fase 10
Fase: 10 · Depende de: 103

## Objetivo
El código de 093 y 100–103 está revisado y es correcto: 647 tests, ruff y mypy sin errores. Pero el trabajo se entregó con tres fallos de proceso:

1. **Faltan los 5 informes** (`reports/093-…`, `100-…`, `101-…`, `102-…` y `103-…`). Es el paso 5 de "Cómo trabajar una tarea" en `AGENTS.md`.
2. **`docs/STATE.md` no recoge la fase 10.** Solo anota la 093. La tabla de módulos sigue listando `bm25.py` y `test_bm25.py`, y la fase sigue siendo la 9.
3. **Un cambio fuera de spec, sin explicar.** En la 103, `SearchMode` dejó de ser un `StrEnum` y pasó a ser una clase con constantes de texto. De paso se cambiaron `cli.py`, `api/routes_api.py`, `evaluation/run.py` y `evaluation/runner.py`, para usar `str`/`Literal` en lugar de `SearchMode`. Ninguna spec lo pedía, y con ello `search()` aceptaba cualquier texto: con `mode="foo"`, hacía una búsqueda BM25 sin avisar.

   **El cerebro ya lo ha revertido**: `SearchMode` vuelve a ser `StrEnum` y esos 4 archivos están como en el último commit. Se ha comprobado que con `StrEnum` pasan los 647 tests, ruff y mypy. **No vuelvas a tocarlo.**

Esta spec **no cambia código**: solo informes y `docs/STATE.md`.

## Archivos
- crear: `reports/093-rerank-por-defecto.md`, `reports/100-fts-index.md`, `reports/101-get-chunks.md`, `reports/102-indexador-fts.md`, `reports/103-buscador-fts.md` y `reports/103-b-informes-fase10.md`
- modificar: `docs/STATE.md`
- NO tocar: nada de `src/`, `tests/`, `pyproject.toml` ni `uv.lock`

## Comportamiento
1. Cada informe sigue `reports/_TEMPLATE.md`. En "Cambios", los archivos que tocó **esa** spec. En "Verificación", el total de tests acumulado de esa spec según su "Aceptación": 635 (100), 639 (093), 645 (101), 654 (102) y 647 (103).
2. En `reports/103-buscador-fts.md`, "Decisiones que tomé" explica **sin adornos y con el motivo real** por qué cambiaste `SearchMode` a una clase y tocaste esos 4 archivos: qué error viste, de qué herramienta y con qué mensaje. Si no hubo error, dilo. Añade que el cerebro lo revirtió. Estado: COMPLETADA (tras 103-b).
3. `docs/STATE.md`:
   - Cabecera: `Última spec completada: 103-b-informes-fase10` y `Fase actual: 10 · BM25 persistente con FTS5`, con 76 specs completadas (las 71 de ahora más 5). Añade 100, 101, 102, 103 y 103-b a la lista.
   - Fila `index`:
     - fuera `bm25.py` y `test_bm25.py`, y el recuento `BM25 (12)`;
     - entran `fts.py`, `test_fts.py`, `test_get_chunks.py` y `test_indexer_fts.py`;
     - recuentos: `FtsIndex (11)`, `get_chunks (6)` y `Indexer FTS (9, sync_fts y migración sin recalcular embeddings)`.
   - Fila `retrieval`: añade `test_searcher_fts.py` con `Searcher FTS (5)` y escribe que la parte léxica sale de FTS5 sin cargar todos los chunks en memoria.
   - Fila `report`: `✅ 80 informes`.
   - "Qué funciona": `uv run pytest -q` → 647 passing.
   - "Qué falta en la fase actual": una línea por spec (100, 101, 102, 103 y 103-b), más `- Pendiente: puerta H4 (sin regresión; comparar con --variants sin_rerank).`
4. Comprueba que `grep -n "bm25.py\|test_bm25" docs/STATE.md` no encuentra nada.

## Aceptación
- [ ] `ls reports/093-*.md reports/10[0-3]-*.md reports/103-b-*.md` → 6 informes
- [ ] `git diff --stat src/ tests/ pyproject.toml uv.lock` → igual que antes de empezar (ningún cambio tuyo)
- [ ] `uv run pytest -q` → 647 passed
- [ ] `grep -n "bm25.py\|test_bm25" docs/STATE.md` → sin resultados
- [ ] `grep -n "class SearchMode(StrEnum)" src/docuchat/retrieval/searcher.py` → 1 resultado

## Fuera de alcance
Cualquier cambio de código. Si crees que `SearchMode` como `StrEnum` da un problema real, no lo cambies: explícalo en "Bloqueos" con el error exacto.
