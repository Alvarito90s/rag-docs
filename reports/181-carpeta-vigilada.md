# Informe 181 · Carpeta vigilada
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `src/docuchat/api/watcher.py` (nuevo):
  - `snapshot(root)` hace una foto de la carpeta con los archivos de `scan_folder`: ruta → (`mtime_ns`, tamaño);
  - `FolderWatcher` tiene `check` (espera una vuelta sin cambios antes de lanzar la ingesta y la reintenta si hay otra en marcha), `start`, `stop` e `is_running`.
- `src/docuchat/config.py`: `watch_enabled=False` y `watch_interval=5.0`.
- `src/docuchat/api/app.py`:
  - `Services.watcher` y `Services.ingest_if_idle`;
  - `lifespan` en `create_app`, que arranca el hilo con la app y lo para al cerrarla.
- `src/docuchat/cli.py`: `serve --watch` y el mensaje «Vigilando {carpeta} cada N s». El archivo tiene ahora 274 líneas.
- `tests/api/test_watcher.py` (10).

## Verificación
- `uv run pytest -q tests/api/test_watcher.py` → 10 passed
- `uv run pytest -q` → 811 passed
- ruff, format y `mypy src` → sin errores
- Prueba real con la app falsa (`watch_interval=0.5`) contra una copia temporal de `samples`:
  - al copiar `horario.txt` en la carpeta, aparece en `/api/documents` en unos 1,5 s;
  - al borrarlo, desaparece en otros 1,5 s («1 eliminados» en `/documents`).

## Decisiones que tomé
- **Sondeo con la stdlib y no `watchdog`**: no añade dependencias, y comparar `mtime` y tamaño de unos cientos de archivos cada 5 s cuesta muy poco.
- **El hilo arranca en el `lifespan` y no en `Services`**. Así los cientos de tests que crean la app sin `with TestClient(...)` no lanzan hilos.
- **`/api/health` no informa de la vigilancia**: su test compara el diccionario exacto (contrato de la spec 053). El estado se ve en el mensaje de `serve`.

## Bloqueos y dudas
- Ninguno.
- Visto al probar la 180 y la 181 a 375 px: la **tabla de `/documents` desborda en horizontal** (569 px). No viene de esta fase: el formulario de subida cabe, y lo que se sale es la tabla, que es así desde la spec 056. Queda como pendiente: un contenedor con `overflow-x: auto` o columnas que se recojan en móvil.
