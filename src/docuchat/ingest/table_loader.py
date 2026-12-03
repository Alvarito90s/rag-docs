"""Loaders de XLSX y CSV: cada fila con sus encabezados ('Región: Norte | Importe: 300')."""

import csv
import io
from collections.abc import Iterable, Sequence
from datetime import date, datetime, time
from pathlib import Path

import openpyxl

from docuchat.ingest.cleaning import normalize_whitespace
from docuchat.models import Page

CSV_SNIFF_CHARS = 4096
CSV_DELIMITERS = ",;\t|"


def format_cell(value: object) -> str:
    """Texto de una celda: fechas ISO, floats enteros sin decimales, bool como sí/no."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "sí" if value else "no"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        if value.time() == time(0, 0):
            return value.date().isoformat()
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return str(value).strip()


def column_name(headers: Sequence[str], index: int) -> str:
    """Encabezado de la columna index, o 'Columna N' si está vacío o no existe."""
    if index < len(headers) and headers[index]:
        return headers[index]
    return f"Columna {index + 1}"


def rows_to_text(rows: Iterable[Sequence[object]]) -> str:
    """Una línea por fila con 'Encabezado: valor'; la primera fila no vacía son los encabezados."""
    cleaned = [[format_cell(v) for v in row] for row in rows]
    cleaned = [row for row in cleaned if any(row)]
    if not cleaned:
        return ""
    headers, data = cleaned[0], cleaned[1:]
    if not data:
        return " | ".join(h for h in headers if h)
    lines = []
    for row in data:
        pairs = [f"{column_name(headers, i)}: {v}" for i, v in enumerate(row) if v]
        lines.append(" | ".join(pairs))
    return "\n".join(lines)


def load_xlsx(path: Path) -> list[Page]:
    """Una página por hoja con datos (heading = nombre de la hoja); las vacías no renumeran."""
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        pages: list[Page] = []
        for number, sheet in enumerate(workbook.worksheets, start=1):
            text = normalize_whitespace(rows_to_text(sheet.iter_rows(values_only=True)))
            if text.strip():
                pages.append(Page(number=number, text=text, heading=sheet.title))
        return pages
    finally:
        workbook.close()


def read_csv_text(path: Path) -> str:
    """Contenido del CSV en UTF-8 (con o sin BOM) o, si no lo es, en cp1252."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def load_csv(path: Path) -> list[Page]:
    """Un CSV como una página; separador detectado entre , ; tabulador y |."""
    content = read_csv_text(path)
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(
            content[:CSV_SNIFF_CHARS], delimiters=CSV_DELIMITERS
        )
    except csv.Error:
        dialect = csv.excel
    text = normalize_whitespace(rows_to_text(csv.reader(io.StringIO(content), dialect)))
    if not text.strip():
        return []
    return [Page(number=1, text=text)]
