"""Loader de PPTX: una página por diapositiva (título, formas, tablas, grupos y notas)."""

from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.shapes.base import BaseShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.shapes.group import GroupShape

from docuchat.ingest.cleaning import normalize_whitespace
from docuchat.models import Page


def shape_texts(shape: BaseShape) -> list[str]:
    """Textos de una forma: recursivo en grupos, una línea por fila en tablas."""
    texts: list[str] = []
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP and isinstance(shape, GroupShape):
        for child in shape.shapes:
            texts.extend(shape_texts(child))
    elif isinstance(shape, GraphicFrame) and shape.has_table:
        rows = (" | ".join(c.text.strip() for c in row.cells) for row in shape.table.rows)
        texts.append("\n".join(rows))
    elif shape.has_text_frame:
        texts.append(shape.text_frame.text)  # type: ignore[attr-defined]
    return [t.strip() for t in texts if t.strip()]


def load_pptx(path: Path) -> list[Page]:
    """Una página por diapositiva con texto; las vacías no se renumeran."""
    pages: list[Page] = []
    for number, slide in enumerate(Presentation(str(path)).slides, start=1):
        title_shape = slide.shapes.title
        title = title_shape.text_frame.text.strip() if title_shape is not None else ""
        parts = [title] if title else []
        for shape in slide.shapes:
            if title_shape is not None and shape.shape_id == title_shape.shape_id:
                continue
            parts.extend(shape_texts(shape))
        if slide.has_notes_slide:
            notes_frame = slide.notes_slide.notes_text_frame
            notes = notes_frame.text.strip() if notes_frame is not None else ""
            if notes:
                parts.append(f"Notas: {notes}")
        text = normalize_whitespace("\n\n".join(parts))
        if text.strip():
            pages.append(Page(number=number, text=text, heading=title or None))
    return pages
