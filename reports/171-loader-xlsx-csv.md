# Informe 171 · Loaders de XLSX y CSV
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `pyproject.toml` y `uv.lock`:
  - añadido `openpyxl>=3.1,<4` (se instala la 3.1.5);
  - `openpyxl.*` entra en el override `ignore_missing_imports` de mypy, como `docx.*`, porque el paquete no trae tipos.
- `src/docuchat/ingest/table_loader.py` (nuevo):
  - `format_cell`, `column_name` y `rows_to_text`;
  - `load_xlsx`: una página por hoja, con el nombre de la hoja como `heading`;
  - `read_csv_text` y `load_csv`.
- `src/docuchat/models.py`: `DocType.XLSX` y `DocType.CSV`.
- `src/docuchat/ingest/scanner.py`: `.xlsx` y `.csv` en `LOADERS`.
- `tests/ingest/test_table_loader.py` (15, de ellos 9 del parametrizado).

## Verificación
- `uv run pytest -q tests/ingest/test_table_loader.py` → 15 passed
- ruff, format y `mypy src` → sin errores
- Antes de escribir el loader comprobé con un libro de prueba cómo lee openpyxl en modo `read_only` y `data_only`:
  - los `float` enteros vuelven como `int`;
  - las fechas, como `datetime` a medianoche;
  - una hoja vacía da 0 filas;
  - una fórmula sin valor guardado da `None`.

## Decisiones que tomé
- **Cada fila lleva sus encabezados.** El texto crece, pero cualquier fragmento se entiende sin la cabecera de la tabla, que es lo que necesita la búsqueda.
- **No añadí `types-openpyxl`.** Sería otra dependencia sin autorizar, así que usé el mismo override que ya tenía `docx`.

## Bloqueos y dudas
- Ninguno.
