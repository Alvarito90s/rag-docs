"""Tests de la spec 180: subir documentos desde la web."""

import io
import threading
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from docuchat.api.app import Services
from docuchat.api.uploads import accept_attribute, safe_upload_name, store_files
from docuchat.config import Settings

PROJECT = Path(__file__).resolve().parents[2]
ASSETS_180 = PROJECT / "tasks" / "assets" / "180"
TEMPLATES = PROJECT / "src" / "docuchat" / "api" / "templates"
NOTA = ("nota.txt", b"La sala de reuniones se reserva con dos dias de antelacion.", "text/plain")


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("a.pdf", "a.pdf"),
        ("../../etc/a.pdf", "a.pdf"),
        ("C:\\x\\b.docx", "b.docx"),
        (".a.pdf", None),
        ("~$a.docx", None),
        ("a.exe", None),
        ("", None),
        (None, None),
    ],
)
def test_safe_upload_name(filename: str | None, expected: str | None) -> None:
    assert safe_upload_name(filename) == expected


def test_store_files(tmp_path: Path) -> None:
    files = [
        ("a.txt", io.BytesIO(b"hola")),
        ("b.txt", io.BytesIO(b"x" * 11)),
        ("a.txt", io.BytesIO(b"otra")),
        ("c.md", io.BytesIO(b"")),
        ("d.exe", io.BytesIO(b"x")),
    ]
    outcome = store_files(tmp_path, files, overwrite=False, max_bytes=10)
    assert outcome.saved == ["a.txt"]
    reasons = dict(outcome.skipped)
    assert reasons["b.txt"].startswith("supera")
    assert reasons["a.txt"] == "repetido en la subida"
    assert reasons["c.md"] == "archivo vacío"
    assert reasons["d.exe"] == "nombre no válido o formato no soportado"
    assert (tmp_path / "a.txt").read_bytes() == b"hola"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.txt"]


def test_store_overwrite(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("viejo")
    skipped = store_files(
        tmp_path, [("a.txt", io.BytesIO(b"nuevo"))], overwrite=False, max_bytes=99
    )
    assert skipped.skipped == [("a.txt", "ya existe")]
    saved = store_files(tmp_path, [("a.txt", io.BytesIO(b"nuevo"))], overwrite=True, max_bytes=99)
    assert saved.saved == ["a.txt"]
    assert (tmp_path / "a.txt").read_text() == "nuevo"


def test_api_upload_ingesta(client: TestClient, services: Services) -> None:
    resp = client.post("/api/upload", files=[("files", NOTA)])
    data = resp.json()
    assert resp.status_code == 200
    assert data["saved"] == ["nota.txt"] and data["skipped"] == []
    assert (services.settings.documents_dir / "nota.txt").is_file()
    job = data["job"]
    assert job is not None
    assert services.jobs.wait(job["id"]).status == "done"
    assert "nota.txt" in [d["source"] for d in client.get("/api/documents").json()]


def test_api_upload_sin_ingesta(client: TestClient, services: Services) -> None:
    data = client.post("/api/upload", files=[("files", NOTA)], data={"ingest": "false"}).json()
    assert data["saved"] == ["nota.txt"]
    assert data["job"] is None
    assert services.jobs.latest() is None


def test_api_upload_rechazado(client: TestClient, services: Services) -> None:
    data = client.post("/api/upload", files=[("files", ("x.exe", b"MZ", "x"))]).json()
    assert data["saved"] == [] and data["job"] is None
    assert data["skipped"] == [
        {"name": "x.exe", "reason": "nombre no válido o formato no soportado"}
    ]
    assert not (services.settings.documents_dir / "x.exe").exists()


def test_api_upload_ingesta_ocupada(
    client: TestClient, services: Services, embedder: object
) -> None:
    block = threading.Event()
    embedder.block = block  # type: ignore[attr-defined]
    running = services.jobs.start()
    try:
        data = client.post("/api/upload", files=[("files", NOTA)]).json()
        assert data["saved"] == ["nota.txt"]
        assert data["job"] is None
        assert data["message"].startswith("Ya hay una ingesta en marcha")
    finally:
        block.set()
        services.jobs.wait(running.id)


def test_ui_upload(client: TestClient, services: Services) -> None:
    resp = client.post("/ui/upload", files=[("files", NOTA)])
    assert resp.status_code == 200
    assert 'id="upload-result"' in resp.text
    assert "Subidos: nota.txt" in resp.text
    assert 'hx-get="/ui/ingest/' in resp.text
    latest = services.jobs.latest()
    assert latest is not None
    services.jobs.wait(latest.id)


def test_documents_formulario(client: TestClient) -> None:
    page = client.get("/documents").text
    assert 'hx-encoding="multipart/form-data"' in page
    assert 'accept=".csv,.docx,.eml,.md,.pdf,.pptx,.txt,.xlsx"' in page


def test_copias_exactas_180() -> None:
    # documents.html y _upload.html se comparan con tasks/assets/200/ (rediseño de la UI)
    origenes = {
        "documents.html": ASSETS_180.parent / "200",
        "_upload.html": ASSETS_180.parent / "200",
    }
    for nombre, origen in origenes.items():
        assert (origen / nombre).read_bytes() == (TEMPLATES / nombre).read_bytes(), (
            f"{nombre} difiere de {origen}"
        )


def test_accept_attribute(api_settings: Settings) -> None:
    assert accept_attribute() == ".csv,.docx,.eml,.md,.pdf,.pptx,.txt,.xlsx"
    assert api_settings.upload_max_mb == 50


def test_resultado_tras_recarga(client: TestClient, services: Services) -> None:
    resp = client.post("/ui/upload", files=[("files", NOTA), ("files", ("virus.exe", b"MZ", "x"))])
    assert resp.status_code == 200
    latest = services.jobs.latest()
    assert latest is not None
    services.jobs.wait(latest.id)
    first = client.get("/documents").text
    assert "Subidos: nota.txt" in first
    assert "virus.exe: nombre no válido o formato no soportado" in first
    assert "Subidos:" not in client.get("/documents").text
