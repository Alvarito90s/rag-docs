# 180 · Subir documentos desde la web
Fase: 18 · Depende de: 172 · Dependencia nueva: `python-multipart` (autorizada en `AGENTS.md`; FastAPI la necesita para leer formularios multipart)

## Objetivo
Hoy, para añadir un documento hay que copiarlo a mano en `documents_dir` y pulsar «Actualizar índice». Con esta spec, `/documents` tiene un formulario para subir uno o varios archivos. Se guardan en la carpeta y se lanza la ingesta incremental, que solo procesa lo nuevo. También existe `POST /api/upload` para scripts.

## Archivos
- crear:
  - `src/docuchat/api/uploads.py` (nombres seguros y guardado);
  - `src/docuchat/api/routes_upload.py` (`POST /api/upload` y `POST /ui/upload`).
- modificar:
  - `src/docuchat/config.py` (`upload_max_mb`);
  - `src/docuchat/api/app.py` (registrar el router);
  - `src/docuchat/api/routes_web.py` (`documents_page` pasa `accept`);
  - `pyproject.toml` y `uv.lock` (`python-multipart`).
- copiar tal cual desde `tasks/assets/180/`: `templates/documents.html` y `templates/_upload.html` (nuevo)
- cambio autorizado: la copia exacta de `documents.html` en `tests/api/test_indexed.py` pasa a comparar con `tasks/assets/180/`
- crear: `tests/api/test_upload.py`

## Interfaz
```python
# config.py
upload_max_mb: int = Field(default=50, gt=0)   # tamaño máximo por archivo subido

# api/uploads.py
@dataclass(frozen=True)
class UploadOutcome:
    saved: list[str]                   # nombres guardados, en orden
    skipped: list[tuple[str, str]]     # (nombre recibido, motivo)

def safe_upload_name(filename: str | None) -> str | None: ...
def store_files(root: Path, files: Sequence[tuple[str | None, BinaryIO]], *,
                overwrite: bool, max_bytes: int) -> UploadOutcome: ...
def accept_attribute() -> str: ...     # ".csv,.docx,.eml,.md,.pdf,.pptx,.txt,.xlsx"

# api/routes_upload.py
def handle_upload(services: Services, files: list[UploadFile], overwrite: bool,
                  ingest: bool) -> dict[str, object]: ...
```

## Comportamiento
1. `safe_upload_name`:
   - se queda solo con el nombre, sin carpetas: `PureWindowsPath(filename).name` acepta tanto `/` como `\`;
   - quita los espacios de los extremos;
   - devuelve `None` si el nombre queda vacío, empieza por `.` o por `~$` (los ignoraría el escáner) o no tiene loader (`is_supported`).
2. `store_files`:
   - procesa cada archivo en orden y lo guarda en `root` (no en subcarpetas);
   - descarta los que no cumplen alguno de estos motivos:
     - «nombre no válido o formato no soportado»;
     - «repetido en la subida» (el mismo nombre dos veces);
     - «ya existe» (si `overwrite` es falso);
     - «archivo vacío»;
     - «supera {N} MB»;
   - lee como mucho `max_bytes + 1` bytes para no cargar en memoria un archivo enorme;
   - escribe en un temporal oculto, `.{nombre}.part`, y lo mueve con `os.replace`. Así una ingesta que lea la carpeta a la vez no ve un archivo a medias.
3. `accept_attribute`: las extensiones de `LOADERS`, ordenadas y separadas por comas.
4. `handle_upload`:
   - llama a `store_files(settings.documents_dir, …, max_bytes=upload_max_mb * 1024 * 1024)`;
   - si `ingest` es cierto y se guardó al menos un archivo, lanza `services.jobs.start()`. Con `JobRunningError`, no hay job y `message` es «Ya hay una ingesta en marcha: pulsa Actualizar índice cuando termine»;
   - devuelve `{"saved": [...], "skipped": [{"name", "reason"}], "job": job_to_dict | None, "message": str | None}`.
5. `POST /api/upload` (multipart: `files` repetido, `overwrite` booleano con `False` por defecto e `ingest` booleano con `True` por defecto) devuelve el diccionario de `handle_upload`.
6. `POST /ui/upload` (mismo formulario) devuelve el fragmento `_upload.html`:
   - `<div id="upload-result">` con «Subidos: a, b.» (clase `ok`), un párrafo `error` por archivo descartado y el `message` como `warning`;
   - si hay job, un `<div hx-get="/ui/ingest/{id}" hx-trigger="load" hx-target="#job" hx-swap="outerHTML">` que pone en marcha el progreso de siempre. Al terminar la ingesta, `_job.html` devuelve `HX-Refresh` y la lista de documentos se recarga.
   - **la recarga borraría el resultado** (por ejemplo, el aviso de un archivo rechazado). Por eso, si se lanzó un job, `ui_upload` guarda el resultado en `Services.last_upload`, y `documents_page` lo pasa una sola vez a la plantilla como `upload` y lo borra.
7. `documents.html` (asset 180): bajo los botones de ingesta, un formulario con estos elementos:
   - `hx-post="/ui/upload"`, `hx-encoding="multipart/form-data"`, `hx-target="#upload-result"` y `hx-swap="outerHTML"`;
   - `<input type="file" name="files" multiple required accept="{{ accept }}">`;
   - una casilla `overwrite` («Sustituir si ya existen»);
   - el botón «Subir e indexar»;
   - debajo, `_upload.html` con `upload` si lo hay (sin job), o un `<div id="upload-result"></div>` vacío.

## Tests obligatorios
`tests/api/test_upload.py`:
1. `test_safe_upload_name`, parametrizado:
   - `"a.pdf"` → `"a.pdf"`, `"../../etc/a.pdf"` → `"a.pdf"` y `"C:\\x\\b.docx"` → `"b.docx"`;
   - `".a.pdf"`, `"~$a.docx"`, `"a.exe"`, `""` y `None` → `None`.
2. `test_store_files`, con `max_bytes=10`:
   - un archivo válido se guarda, y otro de 11 bytes se descarta por «supera»;
   - uno repetido, uno vacío y uno `.exe` se descartan con su motivo;
   - en la carpeta no quedan archivos `.part`.
3. `test_store_overwrite`: un nombre existente se descarta con «ya existe»; con `overwrite=True`, se sustituye su contenido.
4. `test_api_upload_ingesta`: `POST /api/upload` con un `.txt` lo guarda en `documents_dir` y devuelve un job. Al esperar el job, `/api/documents` incluye el archivo.
5. `test_api_upload_sin_ingesta`: con `ingest=false`, el archivo se guarda y `job` es `None`.
6. `test_api_upload_rechazado`: con un `.exe`, `saved == []`, `job` es `None` y el archivo no existe.
7. `test_api_upload_ingesta_ocupada`: con una ingesta bloqueada en marcha (`embedder.block`), el archivo se guarda, `job` es `None` y llega el `message`.
8. `test_ui_upload`: `POST /ui/upload` devuelve `id="upload-result"`, «Subidos: nota.txt» y `hx-get="/ui/ingest/`.
9. `test_documents_formulario`: `/documents` contiene `hx-encoding="multipart/form-data"` y un `accept` con `.pptx` y `.eml`.
10. `test_copias_exactas_180`: `documents.html` y `_upload.html` son copias exactas de `tasks/assets/180/`.
11. `test_accept_attribute`: `accept_attribute() == ".csv,.docx,.eml,.md,.pdf,.pptx,.txt,.xlsx"`, y `upload_max_mb` vale 50 por defecto.
12. `test_resultado_tras_recarga`: subir por `/ui/upload` un `.txt` y un `.exe`, y esperar el job. El primer `GET /documents` muestra «Subidos: nota.txt» y el motivo del `.exe`; el segundo, ya no.

## Aceptación
- [ ] `uv run pytest -q tests/api/test_upload.py` → 19 passed (8 del parametrizado + 11)
- [ ] `uv run pytest -q` pasa entero (782 + 19 = 801)
- [ ] ruff, format y mypy sin errores
- [ ] Navegador, con modelos falsos: subir dos archivos y ver «Subidos», el progreso y la lista recargada con ellos

## Fuera de alcance
- No se suben carpetas ni se elige subcarpeta.
- No hay autenticación: la app escucha en `127.0.0.1`, como hasta ahora.
- Arrastrar y soltar: basta el selector de archivos del navegador.
- No se borran documentos desde la web.
