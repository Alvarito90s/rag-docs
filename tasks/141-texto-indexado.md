# 141 · Texto indexado de cada documento
Fase: 14 · Depende de: 140

## Objetivo
Una página `/indexed/{source}` que muestra los fragmentos de un documento tal como se indexaron, con su página, su apartado y el contexto que antepone la fase 11. Se llega desde un enlace nuevo en `/documents`.

Es el sitio donde mirar cuando una respuesta no encuentra algo que está en el documento. Así se ve, por ejemplo, si un PDF escaneado no tiene texto o si una tabla salió desordenada. Origen: el "Indexed text" de Open WebUI, en el punto 8 de `docs/PROPUESTA-v1.2.md`.

## Archivos
- modificar: `src/docuchat/index/vector_store.py` (solo el método nuevo `chunks_for_source`)
- modificar: `src/docuchat/api/routes_api.py` (solo la función `indexed_url`)
- modificar: `src/docuchat/api/routes_web.py` (la ruta nueva)
- copiar tal cual desde los assets:
  - `tasks/assets/141/indexed.html` y `tasks/assets/141/documents.html` a `src/docuchat/api/templates/`;
  - `tasks/assets/140/style.css`, ampliado con `.doc-title`, `.chunk` y `.chunk-head`, a `src/docuchat/api/static/`
- modificar: `tests/api/test_web.py` (solo el cambio autorizado)
- crear: `tests/index/test_chunks_for_source.py` y `tests/api/test_indexed.py`

## Interfaz
```python
# VectorStore
def chunks_for_source(self, source: str) -> list[Chunk]:
    """Los chunks de un documento, ordenados por (page, position); [] si no está."""
# collection.get(where={"source": source}, include=["documents", "metadatas"]) + chunk_from_record

# routes_api.py
def indexed_url(source: str) -> str:  # "/indexed/" + quote(source)

# routes_web.py
@router.get("/indexed/{source:path}", response_class=HTMLResponse)
def indexed_page(request: Request, source: str, services: ServicesDep) -> HTMLResponse: ...
```

## Comportamiento
1. `GET /indexed/{source}` crea un `VectorStore` con las rutas de `settings` y pide `chunks_for_source(source)`:
   - sin chunks → 404 `"Documento no indexado"`;
   - con chunks → `indexed.html` con `source`, `chunks` y `url = file_url(source)`.
2. La plantilla muestra para cada chunk:
   - una cabecera `p. N · fragmento M`, con `M = position + 1`, más `· apartado` si lo hay;
   - el contexto, si no está vacío;
   - el texto.

   Jinja escapa todo, porque el autoescape está activo en `.html`. Cada `<article>` lleva un ancla `id="p{page}-c{position}"`.
3. `/api/documents` **no cambia**: `test_documents_after_ingest` fija su conjunto exacto de claves. Solo la página `/documents` añade `indexed_url` a los datos de la plantilla, y una columna nueva enlaza a "Texto indexado" si el documento tiene fragmentos.

## Cambio autorizado en tests existentes
`tests/api/test_web.py`, `test_copias_exactas_057`: solo comprueba `_job.html` contra `tasks/assets/057/`. `documents.html` pasa a comprobarse contra `tasks/assets/141/` en el test nuevo.

## Tests obligatorios
`tests/index/test_chunks_for_source.py`:
1. `test_orden`: un documento con chunks añadidos desordenados (p. 2 c0, p. 1 c1, p. 1 c0) → `[(1, 0), (1, 1), (2, 0)]`.
2. `test_solo_ese_documento_y_contexto`: con dos documentos, devuelve solo los del pedido, y `context` y `heading` se conservan.
3. `test_inexistente`: `chunks_for_source("nope.pdf") == []`, también con el store vacío.

`tests/api/test_indexed.py` (fixtures de `tests/api/conftest.py`):
4. `test_pagina_indexada`: con `ingested`, `GET /indexed/contrato_servicios.pdf` → 200, contiene el nombre, `"fragmentos indexados"`, `"p. 1 · fragmento 1"` y el texto del primer chunk escapado con `html.escape`.
5. `test_contexto_visible`: `tests/conftest.py` desactiva el contexto de metadatos en todos los tests. Aquí se reactiva con `monkeypatch.setattr("docuchat.index.indexer.make_meta_contextualizer", make_meta_contextualizer)`, se indexa y la página contiene `"Contexto: Documento «contrato_servicios.pdf»."`.
6. `test_404`: `GET /indexed/nope.pdf` → 404.
7. `test_enlaces`: la página `/documents` contiene `href="/indexed/" + quote(source)` para cada documento, y `/api/documents` no tiene la clave `indexed_url`.
8. `test_copias_exactas_141`: `indexed.html` y `documents.html` son idénticos a los de `tasks/assets/141/`, y `style.css`, al de `tasks/assets/140/`.

## Aceptación
- [ ] `uv run pytest -q tests/index/test_chunks_for_source.py tests/api/test_indexed.py` → 8 passed
- [ ] `uv run pytest -q` pasa entero (692 + 8 = 700)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] En el navegador: `/documents` → "Texto indexado" de un PDF muestra sus fragmentos con contexto.

## Fuera de alcance
No hay edición de fragmentos ni búsqueda dentro de la página.
