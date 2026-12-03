"""Tests de la spec 172: loader de correos .eml."""

from email.message import EmailMessage
from pathlib import Path

from docuchat.ingest.eml_loader import load_eml
from docuchat.ingest.html_text import html_to_text
from docuchat.ingest.scanner import load_document
from docuchat.models import DocType

HTML = (
    "<html><head><style>x{}</style></head><body><p>Hola&nbsp;<b>Marta</b></p>"
    "<table><tr><td>a</td><td>b</td></tr></table><script>no()</script></body></html>"
)


def make_message(subject: str = "Renovación") -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = "Marta <marta@example.com>"
    msg["To"] = "equipo@example.com"
    msg["Date"] = "Fri, 27 Nov 2026 10:00:00 +0100"
    return msg


def save(msg: EmailMessage, path: Path) -> Path:
    path.write_bytes(msg.as_bytes())
    return path


def test_html_to_text() -> None:
    text = html_to_text(HTML)
    assert "Hola Marta" in text
    assert "a | b" in text.splitlines()
    assert "x{}" not in text and "no()" not in text


def test_texto_plano(tmp_path: Path) -> None:
    msg = make_message()
    msg.set_content("La renovación vence el 31 de enero.")
    (page,) = load_eml(save(msg, tmp_path / "a.eml"))
    assert page.text.startswith("Asunto: Renovación")
    assert "De: Marta <marta@example.com>" in page.text
    assert "La renovación vence el 31 de enero." in page.text
    assert page.heading == "Renovación"


def test_prefiere_plano(tmp_path: Path) -> None:
    msg = make_message()
    msg.set_content("Versión en texto plano.")
    msg.add_alternative("<p>Versión <b>HTML</b>.</p>", subtype="html")
    (page,) = load_eml(save(msg, tmp_path / "a.eml"))
    assert "Versión en texto plano." in page.text
    assert "HTML" not in page.text


def test_solo_html(tmp_path: Path) -> None:
    msg = make_message()
    msg.set_content(HTML, subtype="html")
    (page,) = load_eml(save(msg, tmp_path / "a.eml"))
    assert "Hola Marta" in page.text
    assert "<p>" not in page.text and "<b>" not in page.text and "<html>" not in page.text


def test_adjuntos(tmp_path: Path) -> None:
    msg = make_message()
    msg.set_content("Te envío el informe.")
    msg.add_attachment(
        b"%PDF-SECRETO", maintype="application", subtype="pdf", filename="informe.pdf"
    )
    (page,) = load_eml(save(msg, tmp_path / "a.eml"))
    assert page.text.endswith("Adjuntos: informe.pdf")
    assert "SECRETO" not in page.text


def test_scanner_eml(tmp_path: Path) -> None:
    msg = make_message()
    msg.set_content("x")
    save(msg, tmp_path / "a.eml")
    assert load_document(tmp_path / "a.eml", tmp_path).doc_type == DocType.EML
