# 170 · Loader de PPTX
Fase: 17 · Depende de: — · Dependencia nueva: `python-pptx` (autorizada en `AGENTS.md`)

## Objetivo
Indexar presentaciones de PowerPoint. Cada diapositiva es una página, así que la cita «[presentación.pptx, p. 4]» apunta a la diapositiva 4. Se indexa el texto de las formas, las tablas, los grupos y las notas del orador.

## Archivos
- crear: `src/docuchat/ingest/pptx_loader.py`
- modificar:
  - `src/docuchat/models.py` (`DocType.PPTX = "pptx"`);
  - `src/docuchat/ingest/scanner.py` (`".pptx"` en `LOADERS`);
  - `pyproject.toml` y `uv.lock` (`python-pptx>=1.0,<2`, con `uv add`).
- cambio autorizado: `tests/ingest/test_scanner.py` (tests 4 y 7) y `tests/test_models.py` (`test_doc_type_str_enum`) usaban `pptx` como ejemplo de formato no soportado; pasan a usar `odp`.
- crear: `tests/ingest/test_pptx_loader.py`

## Interfaz
```python
def shape_texts(shape: BaseShape) -> list[str]: ...   # texto de una forma (recursivo en grupos)
def load_pptx(path: Path) -> list[Page]: ...
```

## Comportamiento
1. Se recorren las diapositivas en orden. La página `number` es la posición de la diapositiva, empezando en 1.
2. Para cada diapositiva:
   - `heading` es el texto del título (`slide.shapes.title`), sin espacios en los extremos, o `None` si no hay título o está vacío;
   - el texto empieza por el título y sigue con el resto de formas en el orden de `slide.shapes`, sin repetir el título.
3. `shape_texts(shape)`:
   - un grupo (`MSO_SHAPE_TYPE.GROUP`) devuelve los textos de sus formas, de forma recursiva;
   - una tabla da una línea por fila, con las celdas separadas por `" | "`;
   - una forma con texto da `text_frame.text`;
   - el resto (imágenes, gráficos) no da nada;
   - se descartan los textos vacíos.
4. Si la diapositiva tiene notas con texto, se añade al final un párrafo `Notas: {texto}`.
5. Las partes se unen con `"\n\n"` y se aplica `normalize_whitespace`. Las diapositivas sin texto no generan página, pero conservan su número: las siguientes no se renumeran.

## Tests obligatorios
`tests/ingest/test_pptx_loader.py`. Las presentaciones se crean en `tmp_path` con `python-pptx`; no hay archivos binarios en el repositorio.
1. `test_titulo_y_cuerpo`: una diapositiva con título «Ventas 2026» y el cuerpo «Crecen un 12 %» da `heading == "Ventas 2026"`, y el texto empieza por el título y contiene el cuerpo una sola vez.
2. `test_tabla_y_grupo`: una tabla de 2x2 da la línea `"Norte | 300"`, y un cuadro de texto dentro de un grupo aparece en el texto.
3. `test_notas`: las notas «Dato de marzo» acaban en `"Notas: Dato de marzo"`.
4. `test_vacia_conserva_numeros`: con las diapositivas 1 con texto, 2 vacía y 3 con texto, las páginas tienen los números `[1, 3]`.
5. `test_scanner_pptx`: `load_document` de un `.pptx` da `DocType.PPTX`, y `is_supported(Path("a.PPTX"))` es cierto.

## Aceptación
- [ ] `uv run pytest -q tests/ingest/test_pptx_loader.py` → 5 passed
- [ ] `uv run pytest -q` pasa entero (756 + 5 = 761)
- [ ] ruff, format y mypy sin errores

## Fuera de alcance
- No se leen las imágenes ni el texto de los gráficos, ni se hace OCR.
- No se convierte a PDF para mostrar la diapositiva: `/files/` sirve el `.pptx` tal cual y `#page=N` no tiene efecto.
