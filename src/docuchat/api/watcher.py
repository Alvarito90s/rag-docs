"""Carpeta vigilada por sondeo: lanza una ingesta cuando documents_dir cambia y se estabiliza."""

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from docuchat.ingest.scanner import scan_folder

logger = logging.getLogger(__name__)

Snapshot = dict[str, tuple[int, int]]  # source → (mtime_ns, tamaño)


def snapshot(root: Path) -> Snapshot:
    """Foto de los archivos que indexaría la ingesta; {} si la carpeta no existe."""
    if not root.is_dir():
        return {}
    result: Snapshot = {}
    for path in scan_folder(root):
        try:
            stat = path.stat()
        except FileNotFoundError:  # borrado entre el escaneo y el stat
            continue
        result[path.relative_to(root).as_posix()] = (stat.st_mtime_ns, stat.st_size)
    return result


class FolderWatcher:
    """Llama a on_change cuando la carpeta cambia y pasa una vuelta sin cambiar."""

    def __init__(self, root: Path, interval: float, on_change: Callable[[], bool]) -> None:
        self._root = root
        self._interval = interval
        self._on_change = on_change
        self._indexed: Snapshot | None = None
        self._pending: Snapshot | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def check(self) -> bool:
        """Un paso; True si la carpeta estaba estable y on_change lanzó la ingesta."""
        now = snapshot(self._root)
        if now == self._indexed:
            self._pending = None
            return False
        if now != self._pending:
            self._pending = now  # sigue cambiando: se espera una vuelta más
            return False
        if not self._on_change():
            return False  # ingesta en marcha: se reintenta en la vuelta siguiente
        self._indexed, self._pending = now, None
        return True

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                self.check()
            except Exception:  # noqa: BLE001 — el hilo no debe morir por un fallo puntual
                logger.exception("Fallo al vigilar %s", self._root)

    def start(self) -> None:
        """Arranca el hilo de vigilancia (una sola vez)."""
        if self.is_running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="docuchat-watch", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Para el hilo y espera a que termine."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    @property
    def is_running(self) -> bool:
        """True si el hilo está vivo."""
        return self._thread is not None and self._thread.is_alive()
