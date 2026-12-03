# 181 · Carpeta vigilada
Fase: 18 · Depende de: 180 · Sin dependencias nuevas: sondeo con la stdlib, sin `watchdog`

## Objetivo
Que los documentos que se copian, cambian o borran en `documents_dir` se indexen solos mientras la app está abierta, sin pulsar «Actualizar índice». La ingesta ya es incremental: añade, actualiza y elimina por hash. Así que basta con lanzarla cuando la carpeta cambia.

Va detrás del flag **`watch_enabled=False`**. Para activarlo: `docuchat serve --watch` o `DOCUCHAT_WATCH_ENABLED=true`.

## Archivos
- crear: `src/docuchat/api/watcher.py`
- modificar:
  - `src/docuchat/config.py` (`watch_enabled` y `watch_interval`);
  - `src/docuchat/api/app.py` (`Services.watcher`, `Services.ingest_if_idle` y el `lifespan` que arranca y para el hilo);
  - `src/docuchat/cli.py` (`serve --watch`).
- crear: `tests/api/test_watcher.py`

## Interfaz
```python
# config.py
watch_enabled: bool = False
watch_interval: float = Field(default=5.0, gt=0)   # segundos entre comprobaciones

# api/watcher.py
Snapshot = dict[str, tuple[int, int]]               # source → (mtime_ns, tamaño)
def snapshot(root: Path) -> Snapshot: ...
class FolderWatcher:
    def __init__(self, root: Path, interval: float, on_change: Callable[[], bool]) -> None: ...
    def check(self) -> bool: ...                    # un paso; True si ha lanzado on_change con éxito
    def start(self) -> None: ...
    def stop(self) -> None: ...
    @property
    def is_running(self) -> bool: ...

# app.py
Services.watcher: FolderWatcher | None
def ingest_if_idle(self) -> bool: ...               # jobs.start(); False si ya hay una en marcha
```

## Comportamiento
1. `snapshot(root)` recoge los archivos de `scan_folder(root)`, es decir, los mismos que indexaría la ingesta, sin ocultos ni temporales. La clave es la ruta relativa con `/`. Si `root` no existe, devuelve `{}`.
2. `FolderWatcher.check()` compara la foto actual con dos guardadas, la «indexada» y la «pendiente»:
   - si la foto es igual a la indexada → no hay nada que hacer. Se olvida la pendiente y devuelve `False`;
   - si es distinta de la pendiente → la carpeta está cambiando. Se guarda como pendiente y devuelve `False`. Así se espera a que una copia larga termine;
   - si es igual a la pendiente, la carpeta lleva una vuelta sin cambiar. Se llama a `on_change()`:
     - si devuelve `True`, la foto pasa a ser la indexada y `check` devuelve `True`;
     - si devuelve `False` (hay una ingesta en marcha), no se toca nada y se reintenta en la vuelta siguiente.
3. Al crearse, no hay foto indexada. Por eso, al arrancar la app, la primera vuelta guarda la foto como pendiente y la segunda lanza una ingesta. Esa ingesta recoge lo que cambió con la app cerrada; si no cambió nada, es barata.
4. `start()` crea un hilo daemon que repite `check()` cada `interval` segundos con `Event.wait`, hasta `stop()`. Una excepción en `check` se registra con `logger.exception` y el bucle sigue. Llamar a `start()` dos veces no crea un segundo hilo.
5. `Services`:
   - si `settings.watch_enabled`, crea `FolderWatcher(settings.documents_dir, settings.watch_interval, self.ingest_if_idle)`; si no, `None`;
   - el hilo **no** arranca en `Services`, sino en el `lifespan` de la app: `start()` al arrancar y `stop()` al cerrar. Así los tests que crean la app sin `with TestClient(...)` no lanzan hilos.
6. `docuchat serve --watch`:
   - usa `settings.model_copy(update={"watch_enabled": True})`;
   - si la vigilancia está activa (por la opción o por la variable de entorno), escribe `Vigilando {documents_dir} cada {interval:g} s` tras la URL.

## Tests obligatorios
`tests/api/test_watcher.py`. Para no esperar al hilo, se llama a `check()` directamente.
1. `test_snapshot`: ignora los ocultos y los no soportados, usa claves relativas con `/` (`sub/b.txt`) y da `{}` si la carpeta no existe.
2. `test_espera_estabilidad`: con una carpeta que no cambia:
   - la primera `check()` da `False` y no llama a `on_change`;
   - la segunda da `True` y la llama una vez;
   - la tercera da `False` y no vuelve a llamarla.
3. `test_cambio_durante_espera`: si un archivo cambia de tamaño entre la primera y la segunda `check()`, la segunda no lanza nada y la tercera sí.
4. `test_ocupado_reintenta`: si `on_change` devuelve `False`, la vuelta siguiente vuelve a llamarla. Cuando devuelve `True`, ya no se llama más.
5. `test_nuevo_y_borrado`: tras la primera indexación, añadir un archivo lanza otra después de dos vueltas, y borrarlo, otra más.
6. `test_hilo`: con `interval=0.01`, `start()` acaba llamando a `on_change` (se espera hasta 2 s). Tras `stop()`, `is_running` es falso; llamar dos veces a `start()` no crea otro hilo.
7. `test_services`:
   - sin el flag, `services.watcher is None`;
   - con el flag, es un `FolderWatcher` que no está en marcha;
   - `ingest_if_idle()` lanza un job; con una ingesta bloqueada en marcha devuelve `False`.
8. `test_lifespan`: con el flag, dentro de `with TestClient(app)` el watcher está en marcha, y al salir ya no.
9. `test_serve_watch`: `serve --watch` (con `uvicorn.run` simulado) pasa a uvicorn una app cuyo `services.watcher` no es `None`, y escribe «Vigilando».
10. `test_defaults`: `watch_enabled` es `False` y `watch_interval` vale `5.0`.

## Aceptación
- [ ] `uv run pytest -q tests/api/test_watcher.py` → 10 passed
- [ ] `uv run pytest -q` pasa entero (801 + 10 = 811)
- [ ] ruff, format y mypy sin errores
- [ ] Prueba real con la app falsa y `watch_interval=0.5`: copiar un archivo en la carpeta → aparece en `/api/documents` en pocos segundos; borrarlo → desaparece.

## Fuera de alcance
- No hay eventos del sistema de ficheros (`watchdog`, FSEvents): con el sondeo basta para carpetas de cientos de documentos.
- No se avisa en la web de que hay una ingesta automática en marcha. `/documents` muestra el último job al cargar, como ahora.
- Si una ingesta automática falla, no se reintenta hasta el siguiente cambio en la carpeta.
