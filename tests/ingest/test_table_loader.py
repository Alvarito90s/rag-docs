"""Tests de la spec 171: loaders de XLSX y CSV."""

from datetime import date, datetime, time
from pathlib import Path

import openpyxl
import pytest

from docuchat.ingest.scanner import load_document
from docuchat.ingest.table_loader import format_cell, load_csv, load_xlsx, rows_to_text
from docuchat.models import DocType


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        (True, "sí"),
        (300.0, "300"),
        (12.5, "12.5"),
        (datetime(2026, 3, 1), "2026-03-01"),
        (datetime(2026, 3, 1, 9, 30), "2026-03-01 09:30"),
        (date(2026, 3, 1), "2026-03-01"),
        (time(9, 5), "09:05"),
        ("  a ", "a"),
    ],
)
def test_format_cell(value: object, expected: str) -> None:
    assert format_cell(value) == expected


def test_rows_to_text() -> None:
    rows = [
        ["Región", None, "Importe"],
        ["Norte", "x", 300.0],
        [None, None, None],
        ["Sur", None, 12.5, "extra"],
    ]
    assert rows_to_text(rows).splitlines() == [
        "Región: Norte | Columna 2: x | Importe: 300",
        "Región: Sur | Importe: 12.5 | Columna 4: extra",
    ]


def test_solo_encabezados() -> None:
    assert rows_to_text([["a", "b"]]) == "a | b"
    assert rows_to_text([]) == ""


def make_workbook(path: Path) -> None:
    wb = openpyxl.Workbook()
    ventas = wb.active
    assert ventas is not None
    ventas.title = "Ventas"
    ventas.append(["Región", "Importe", "Fecha"])
    ventas.append(["Norte", 300.0, datetime(2026, 3, 1)])
    wb.create_sheet("Vacía")
    gastos = wb.create_sheet("Gastos")
    gastos.append(["Concepto", "Importe"])
    gastos.append(["Viajes", 80])
    wb.save(path)


def test_xlsx_hojas(tmp_path: Path) -> None:
    make_workbook(tmp_path / "a.xlsx")
    pages = load_xlsx(tmp_path / "a.xlsx")
    assert [p.number for p in pages] == [1, 3]
    assert [p.heading for p in pages] == ["Ventas", "Gastos"]
    assert "Región: Norte | Importe: 300 | Fecha: 2026-03-01" in pages[0].text.splitlines()


def test_csv_punto_y_coma_cp1252(tmp_path: Path) -> None:
    (tmp_path / "a.csv").write_bytes("Región;Importe\nCórdoba;12\n".encode("cp1252"))
    (page,) = load_csv(tmp_path / "a.csv")
    assert page.text == "Región: Córdoba | Importe: 12"
    assert page.number == 1 and page.heading is None


def test_csv_vacio(tmp_path: Path) -> None:
    (tmp_path / "a.csv").write_text("")
    assert load_csv(tmp_path / "a.csv") == []


def test_scanner_tablas(tmp_path: Path) -> None:
    make_workbook(tmp_path / "a.xlsx")
    (tmp_path / "b.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    assert load_document(tmp_path / "a.xlsx", tmp_path).doc_type == DocType.XLSX
    assert load_document(tmp_path / "b.csv", tmp_path).doc_type == DocType.CSV
