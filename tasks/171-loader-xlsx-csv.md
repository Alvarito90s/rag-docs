# 171 · Loaders de XLSX y CSV
Fase: 17 · Depende de: 170 · Dependencia nueva: `openpyxl` (autorizada en `AGENTS.md`); CSV con la stdlib

## Objetivo
Indexar hojas de cálculo. El problema de las tablas en RAG es que un fragmento cortado a mitad de tabla pierde los encabezados: «Norte | 300» no dice qué es 300. Por eso cada fila se escribe con sus encabezados: `Región: Norte | Importe: 300`. Así cualquier fragmento se entiende solo.

## Archivos
- crear: `src/docuchat/ingest/table_loader.py`
- modificar:
  - `src/docuchat/models.py` (`DocType.XLSX = "xlsx"` y `DocType.CSV = "csv"`);
  - `src/docuchat/ingest/scanner.py` (`.xlsx` y `.csv` en `LOADERS`);
  - `pyproject.toml` y `uv.lock` (`openpyxl>=3.1,<4`).
- crear: `tests/ingest/test_table_loader.py`

## Interfaz
```python
Cell = str | int | float | bool | date | datetime | time | None
def format_cell(value: object) -> str: ...
def rows_to_text(rows: Iterable[Sequence[object]]) -> str: ...
def load_xlsx(path: Path) -> list[Page]: ...
def load_csv(path: Path) -> list[Page]: ...
```

## Comportamiento
1. `format_cell`:
   - `None` → `""`;
   - `bool` → `"sí"` o `"no"`;
   - un `float` entero → sin decimales (`300.0` → `"300"`); el resto de números, con `str`;
   - un `datetime` a medianoche → solo la fecha ISO (`"2026-03-01"`); con hora, `"2026-03-01 09:30"`;
   - `date` → ISO, y `time` → `"HH:MM"`;
   - el texto, sin espacios en los extremos.
2. `rows_to_text`:
   - descarta las filas en las que todas las celdas quedan vacías;
   - la primera fila que queda es la de encabezados. Un encabezado vacío pasa a ser `Columna N` (N empieza en 1);
   - cada fila siguiente da una línea `Encabezado: valor | Encabezado: valor`, sin las celdas vacías. Las celdas que pasan de los encabezados se nombran `Columna N`;
   - si solo hay encabezados, da una línea con ellos separados por `" | "`;
   - sin filas, da `""`.
3. `load_xlsx`:
   - se abre con `openpyxl.load_workbook(path, read_only=True, data_only=True)` y se cierra siempre;
   - una página por hoja, con `number` igual a la posición de la hoja (empezando en 1) y `heading` igual al nombre de la hoja;
   - las hojas vacías no generan página ni renumeran las demás;
   - las fórmulas dan el valor calculado que guardó Excel. Si el archivo no lo tiene (lo generó un programa que no calcula), la celda queda vacía.
4. `load_csv`:
   - se lee en UTF-8 (con o sin BOM); si falla, en `cp1252`;
   - el separador se detecta con `csv.Sniffer().sniff(muestra, delimiters=",;\t|")` sobre los primeros 4096 caracteres. Si no se detecta, se usa `,`;
   - da una sola página (`number=1`, sin `heading`), o ninguna si el texto queda vacío.
5. Antes de crear la página se aplica `normalize_whitespace`.

## Tests obligatorios
`tests/ingest/test_table_loader.py`. Los libros se crean en `tmp_path` con `openpyxl`.
1. `test_format_cell`: parametrizado con `None`, `True`, `300.0`, `12.5`, `datetime(2026, 3, 1)`, `datetime(2026, 3, 1, 9, 30)`, `date(2026, 3, 1)`, `time(9, 5)` y `"  a "`.
2. `test_rows_to_text`: con una fila vacía en medio, un encabezado vacío y una celda que pasa de los encabezados, las líneas son exactamente las esperadas.
3. `test_solo_encabezados`: `rows_to_text([["a", "b"]]) == "a | b"`, y `rows_to_text([]) == ""`.
4. `test_xlsx_hojas`: un libro con las hojas «Ventas» (con datos), «Vacía» y «Gastos» da páginas con números `[1, 3]` y headings `["Ventas", "Gastos"]`. Una de sus líneas es `"Región: Norte | Importe: 300 | Fecha: 2026-03-01"`.
5. `test_csv_punto_y_coma_cp1252`: un CSV en `cp1252` separado por `;` (`"Región;Importe\nCórdoba;12"`) da `"Región: Córdoba | Importe: 12"`.
6. `test_csv_vacio`: un CSV vacío da `[]`.
7. `test_scanner_tablas`: `load_document` da `DocType.XLSX` y `DocType.CSV`.

## Aceptación
- [ ] `uv run pytest -q tests/ingest/test_table_loader.py` → 15 passed (9 del parametrizado + 6)
- [ ] `uv run pytest -q` pasa entero (761 + 15 = 776)
- [ ] ruff, format y mypy sin errores

## Fuera de alcance
- No se leen `.xls` (formato antiguo), `.ods` ni `.xlsm`.
- No hay detección de tablas dentro de la hoja: todas las filas son una única tabla, y su primera fila son los encabezados.
- No se calculan fórmulas.
