"""Loader de correos .eml (stdlib email): cabeceras, cuerpo y nombres de adjuntos."""

from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path

from docuchat.ingest.cleaning import normalize_whitespace
from docuchat.ingest.html_text import html_to_text
from docuchat.models import Page

HEADERS: tuple[tuple[str, str], ...] = (
    ("Subject", "Asunto"),
    ("From", "De"),
    ("To", "Para"),
    ("Cc", "CC"),
    ("Date", "Fecha"),
)


def message_body(msg: EmailMessage) -> str:
    """Cuerpo en texto plano o, si solo hay HTML, convertido a texto."""
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    content = str(part.get_content())
    if part.get_content_type() == "text/html":
        return html_to_text(content)
    return content


def load_eml(path: Path) -> list[Page]:
    """Un correo como una página (heading = asunto)."""
    msg = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
    subject = str(msg.get("Subject", "")).strip()
    header_lines = [
        f"{label}: {str(msg[name]).strip()}"
        for name, label in HEADERS
        if msg[name] is not None and str(msg[name]).strip()
    ]
    body = message_body(msg).strip()
    attachments = [a.get_filename() for a in msg.iter_attachments()]
    names = [n for n in attachments if n]
    if not (subject or body or names):
        return []
    parts = ["\n".join(header_lines)] if header_lines else []
    if body:
        parts.append(body)
    if names:
        parts.append("Adjuntos: " + ", ".join(names))
    text = normalize_whitespace("\n\n".join(parts))
    return [Page(number=1, text=text, heading=subject or None)]
