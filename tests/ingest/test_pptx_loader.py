"""Tests de la spec 170: loader de PPTX."""

from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

from docuchat.ingest.pptx_loader import load_pptx
from docuchat.ingest.scanner import is_supported, load_document
from docuchat.models import DocType

TITLE_AND_CONTENT = 1
BLANK = 6


def test_titulo_y_cuerpo(tmp_path: Path) -> None:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[TITLE_AND_CONTENT])
    slide.shapes.title.text = "Ventas 2026"  # type: ignore[union-attr]
    slide.placeholders[1].text_frame.text = "Crecen un 12 %"  # type: ignore[attr-defined]
    prs.save(tmp_path / "a.pptx")
    (page,) = load_pptx(tmp_path / "a.pptx")
    assert page.heading == "Ventas 2026"
    assert page.text.startswith("Ventas 2026")
    assert page.text.count("Ventas 2026") == 1
    assert page.text.count("Crecen un 12 %") == 1


def test_tabla_y_grupo(tmp_path: Path) -> None:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[BLANK])
    table = slide.shapes.add_table(2, 2, Inches(1), Inches(1), Inches(4), Inches(1)).table
    cells = {(0, 0): "Región", (0, 1): "Ventas", (1, 0): "Norte", (1, 1): "300"}
    for (r, c), text in cells.items():
        table.cell(r, c).text = text
    group = slide.shapes.add_group_shape()
    box = group.shapes.add_textbox(Inches(1), Inches(3), Inches(2), Inches(1))
    box.text_frame.text = "Dentro del grupo"
    prs.save(tmp_path / "a.pptx")
    (page,) = load_pptx(tmp_path / "a.pptx")
    assert "Norte | 300" in page.text.splitlines()
    assert "Dentro del grupo" in page.text
    assert page.heading is None


def test_notas(tmp_path: Path) -> None:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[TITLE_AND_CONTENT])
    slide.shapes.title.text = "Resumen"  # type: ignore[union-attr]
    slide.notes_slide.notes_text_frame.text = "Dato de marzo"  # type: ignore[union-attr]
    prs.save(tmp_path / "a.pptx")
    (page,) = load_pptx(tmp_path / "a.pptx")
    assert page.text.endswith("Notas: Dato de marzo")


def test_vacia_conserva_numeros(tmp_path: Path) -> None:
    prs = Presentation()
    for text in ("Uno", None, "Tres"):
        slide = prs.slides.add_slide(prs.slide_layouts[BLANK])
        if text:
            box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))
            box.text_frame.text = text
    prs.save(tmp_path / "a.pptx")
    assert [p.number for p in load_pptx(tmp_path / "a.pptx")] == [1, 3]


def test_scanner_pptx(tmp_path: Path) -> None:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[BLANK])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1)).text_frame.text = "x"
    prs.save(tmp_path / "a.pptx")
    assert load_document(tmp_path / "a.pptx", tmp_path).doc_type == DocType.PPTX
    assert is_supported(Path("a.PPTX"))
