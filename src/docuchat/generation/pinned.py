"""Documentos anclados: su texto entero, página a página, como contexto (spec 150)."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from docuchat.generation.prompts import format_block
from docuchat.ingest.scanner import is_supported, load_document
from docuchat.models import Chunk, SearchResult, make_chunk_id


@dataclass(frozen=True)
class PinnedContext:
    """Páginas de los documentos anclados que caben y avisos de los que no."""

    results: list[SearchResult]
    notes: list[str]


def resolve_source(root: Path, source: str) -> Path | None:
    """Ruta de source dentro de root; None si sale de root, no existe o no es soportado."""
    base = root.resolve()
    path = (base / source).resolve()
    if not path.is_relative_to(base) or not path.is_file() or not is_supported(path):
        return None
    return path


def page_results(path: Path, root: Path) -> list[SearchResult]:
    """Un SearchResult por página con texto (position 0, score 0.0)."""
    doc = load_document(path, root)
    results: list[SearchResult] = []
    for page in doc.pages:
        if not page.text.strip():
            continue
        chunk = Chunk(
            chunk_id=make_chunk_id(doc.source, page.number, 0),
            source=doc.source,
            doc_sha256=doc.sha256,
            page=page.number,
            position=0,
            heading=page.heading,
            text=page.text,
        )
        results.append(SearchResult(chunk=chunk, rank=len(results) + 1, score=0.0))
    return results


def context_chars(results: Sequence[SearchResult]) -> int:
    """Tamaño del contexto numerado que build_context generaría con estos resultados."""
    return len("\n\n".join(format_block(i, r) for i, r in enumerate(results, start=1)))


def load_pinned(root: Path, sources: Sequence[str], max_chars: int) -> PinnedContext:
    """Páginas de los documentos anclados que caben en max_chars, en orden; avisos del resto."""
    admitted: list[SearchResult] = []
    notes: list[str] = []
    for source in dict.fromkeys(sources):
        path = resolve_source(root, source)
        if path is None:
            notes.append(f"«{source}» no se encuentra en la carpeta de documentos.")
            continue
        try:
            pages = page_results(path, root)
        except Exception as e:  # noqa: BLE001 — un documento ilegible no rompe la pregunta
            notes.append(f"«{source}» no se pudo leer: {type(e).__name__}.")
            continue
        if not pages:
            notes.append(f"«{source}» no tiene texto.")
            continue
        if context_chars(admitted + pages) > max_chars:
            notes.append(
                f"«{source}» no cabe entero en el contexto "
                f"({context_chars(pages)} caracteres; máximo {max_chars})."
            )
            continue
        admitted.extend(pages)
    results = [r.model_copy(update={"rank": i}) for i, r in enumerate(admitted, start=1)]
    return PinnedContext(results=results, notes=notes)
