"""Tests de la spec 182: tablas sin desbordar en móvil."""

import re
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
STYLE = PROJECT / "src" / "docuchat" / "api" / "static" / "style.css"


def test_tabla_con_scroll_en_movil() -> None:
    css = STYLE.read_text(encoding="utf-8")
    block = re.search(r"@media \(max-width: 640px\) \{(.*?)\n\}", css, re.S)
    assert block is not None
    assert "table { display: block; overflow-x: auto; }" in block.group(1)


def test_meta_parte_rutas_largas() -> None:
    css = STYLE.read_text(encoding="utf-8")
    assert re.search(r"\.meta \{[^}]*overflow-wrap: anywhere;", css)
