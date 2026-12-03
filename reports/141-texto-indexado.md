# Informe 141 · Texto indexado de cada documento
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `src/docuchat/index/vector_store.py`: `chunks_for_source(source)` usa `collection.get(where={"source": ...})` y ordena por `(page, position)`.
- `src/docuchat/api/routes_api.py`: función `indexed_url(source)`.
- `src/docuchat/api/routes_web.py`:
  - ruta `GET /indexed/{source:path}`, que devuelve 404 si el documento no tiene chunks;
  - la página `/documents` añade `indexed_url` a los datos de su plantilla.
- `templates/indexed.html` y `templates/documents.html`: copiados de `tasks/assets/141/`. `static/style.css` amplía el de la 140 con `.doc-title`, `.chunk` y `.chunk-head`.
- `tests/api/test_web.py`: cambio autorizado. `test_copias_exactas_057` deja solo `_job.html`.
- `tests/index/test_chunks_for_source.py` (3 tests) y `tests/api/test_indexed.py` (5 tests).

## Verificación
- `uv run pytest -q tests/index/test_chunks_for_source.py tests/api/test_indexed.py` → 8 passed
- `uv run pytest -q` → 700 passed
- `uv run ruff check .`, `ruff format --check .` y `uv run mypy src` → sin errores
- Navegador: `/documents` muestra 7 enlaces "Texto indexado". El de `manual_cafetera.pdf` lleva a una página con 11 fragmentos, cada uno con su página, su número, el contexto en cursiva y el texto.

## Decisiones que tomé
- **La primera versión rompía un test existente**, y la corregí sin tocarlo. Añadí `indexed_url` a `/api/documents`, pero `test_documents_after_ingest` fija el conjunto exacto de claves. Ahora la API no cambia: solo la página `/documents` añade `indexed_url` a los datos de su plantilla. La spec se ajustó a esto antes de cerrarla.
- **El test de contexto reactiva el contexto de metadatos.** `tests/conftest.py` lo apaga en todos los tests, y esto no estaba previsto en la primera redacción de la spec. El test lo reactiva con `monkeypatch` antes de indexar.
- La ruta crea un `VectorStore` por petición en lugar de exponer el `_store` privado del `Searcher`. Es una página de consulta y el cliente de Chroma reutiliza el sistema de la misma ruta.

## Bloqueos y dudas
- Ninguno.
