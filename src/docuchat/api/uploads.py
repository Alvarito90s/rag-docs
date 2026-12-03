"""Subida de documentos: nombres seguros y guardado atómico en documents_dir (spec 180)."""

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import BinaryIO

from docuchat.ingest.scanner import LOADERS, is_supported

BAD_NAME = "nombre no válido o formato no soportado"
REPEATED = "repetido en la subida"
EXISTS = "ya existe"
EMPTY = "archivo vacío"


@dataclass(frozen=True)
class UploadOutcome:
    """Resultado de una subida: guardados y descartados con su motivo."""

    saved: list[str]
    skipped: list[tuple[str, str]]


def safe_upload_name(filename: str | None) -> str | None:
    """Solo el nombre (sin carpetas); None si está vacío, es oculto, temporal o no soportado."""
    name = PureWindowsPath(filename or "").name.strip()
    if not name or name.startswith(".") or name.startswith("~$"):
        return None
    if not is_supported(Path(name)):
        return None
    return name


def accept_attribute() -> str:
    """Extensiones con loader para el atributo accept del <input type=file>."""
    return ",".join(sorted(LOADERS))


def store_files(
    root: Path,
    files: Sequence[tuple[str | None, BinaryIO]],
    *,
    overwrite: bool,
    max_bytes: int,
) -> UploadOutcome:
    """Guarda cada archivo en root con escritura atómica; los inválidos van a skipped."""
    saved: list[str] = []
    skipped: list[tuple[str, str]] = []
    root.mkdir(parents=True, exist_ok=True)
    for filename, stream in files:
        received = filename or ""
        name = safe_upload_name(filename)
        if name is None:
            skipped.append((received, BAD_NAME))
            continue
        if name in saved:
            skipped.append((received, REPEATED))
            continue
        target = root / name
        if target.exists() and not overwrite:
            skipped.append((received, EXISTS))
            continue
        data = stream.read(max_bytes + 1)
        if not data:
            skipped.append((received, EMPTY))
            continue
        if len(data) > max_bytes:
            skipped.append((received, f"supera {max_bytes / (1024 * 1024):g} MB"))
            continue
        partial = root / f".{name}.part"
        partial.write_bytes(data)
        os.replace(partial, target)
        saved.append(name)
    return UploadOutcome(saved=saved, skipped=skipped)
