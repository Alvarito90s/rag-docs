# Informe 170 · Loader de PPTX
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27). El humano pidió que autorizara también las dependencias del bloque B: lo dejé anotado en `AGENTS.md`.

## Cambios
- `AGENTS.md`:
  - autorizadas `python-pptx`, `openpyxl` y `python-multipart`;
  - `trafilatura` y `mcp` siguen sin autorizar;
  - formatos nuevos en la primera línea.
- `pyproject.toml` y `uv.lock`: `python-pptx>=1.0,<2` (se instala la 1.0.2, que arrastra `pillow` y `xlsxwriter`).
- `src/docuchat/ingest/pptx_loader.py` (nuevo):
  - `shape_texts` recorre los grupos de forma recursiva y saca las tablas en filas separadas por `" | "`;
  - `load_pptx` genera una página por diapositiva, con el título como `heading` y las notas al final.
- `src/docuchat/models.py`: `DocType.PPTX`.
- `src/docuchat/ingest/scanner.py`: `.pptx` en `LOADERS`.
- Cambio autorizado: `tests/ingest/test_scanner.py` y `tests/test_models.py` usan `odp` en lugar de `pptx` como formato no soportado. El de `test_models.py` lo encontré al pasar la suite completa y lo añadí a la spec.
- `tests/ingest/test_pptx_loader.py` (5).

## Verificación
- `uv run pytest -q tests/ingest` → 56 passed
- ruff, format y `mypy src` → sin errores
- Antes de escribir el loader probé la API de python-pptx con una presentación de prueba: título, marcadores, tabla, grupo y notas. Así comprobé `shape_type`, `has_table`, `has_text_frame` y `has_notes_slide`.

## Decisiones que tomé
- **El título se identifica por `shape_id`** para no repetirlo en el texto.
- **Las diapositivas vacías no se renumeran**: «p. 3» es siempre la diapositiva 3.

## Bloqueos y dudas
- Ninguno.
