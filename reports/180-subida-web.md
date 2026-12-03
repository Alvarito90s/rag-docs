# Informe 180 · Subir documentos desde la web
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `pyproject.toml` y `uv.lock`: `python-multipart>=0.0.20`, autorizada en `AGENTS.md`. Se instala la 0.0.34.
- `src/docuchat/api/uploads.py` (nuevo):
  - `safe_upload_name`, `accept_attribute`, `UploadOutcome` y `store_files`;
  - `store_files` lee como mucho `max_bytes + 1` bytes, escribe en un temporal oculto `.{nombre}.part` y lo mueve con `os.replace`.
- `src/docuchat/api/routes_upload.py` (nuevo):
  - `handle_upload`, `POST /api/upload` (JSON) y `POST /ui/upload` (fragmento HTMX);
  - en la web, si se lanzó un job, el resultado se guarda en `Services.last_upload`.
- `src/docuchat/config.py`: `upload_max_mb=50`.
- `src/docuchat/api/app.py`: registra el router y añade `Services.last_upload`.
- `src/docuchat/api/routes_web.py`: `documents_page` pasa `accept` y, una sola vez, `upload`.
- `templates/documents.html` y `templates/_upload.html` (nuevo) se copian de `tasks/assets/180/`.
- Cambio autorizado: la copia exacta de `documents.html` en `test_indexed.py` compara con `tasks/assets/180/`.
- `tests/api/test_upload.py` (19).

## Verificación
- `uv run pytest -q tests/api/test_upload.py` → 19 passed
- `uv run pytest -q` → 801 passed
- ruff, format y `mypy src` → sin errores
- Navegador, con modelos falsos y una copia temporal de `samples`. Metí los archivos con `DataTransfer`, porque no puedo usar el selector nativo, y pulsé el botón real del formulario.
  - Se subieron `reservas.txt`, `proveedores.csv` y `virus.exe`.
  - Los dos primeros se guardaron e indexaron («2 añadidos, 7 sin cambios»), y la lista se recargó con ellos.

## Decisiones que tomé
- **Encontré un fallo de experiencia en el navegador y lo corregí en la spec.** Al terminar la ingesta, `_job.html` recarga la página (`HX-Refresh`) y el aviso de los archivos rechazados desaparecía antes de poder leerse. Ahora el resultado se guarda en `Services.last_upload` y `/documents` lo muestra una vez tras la recarga, con su test (`test_resultado_tras_recarga`). Lo comprobé de nuevo en el navegador: tras la recarga se ven «Subidos: reservas.txt.» y «virus.exe: nombre no válido o formato no soportado.».
- **`_job.html` y `style.css` no se tocan.** El formulario se ve bien con los estilos que ya había, y así no hace falta otra ronda de copias exactas.
- **Los archivos se guardan siempre en la raíz de `documents_dir`.** El nombre se reduce al nombre base, de modo que `../../etc/a.pdf` se guarda como `a.pdf`.

## Bloqueos y dudas
- Ninguno.
