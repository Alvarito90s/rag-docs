"""Tests de la spec 181: carpeta vigilada."""

import os
import threading
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient
from typer.testing import CliRunner

from docuchat.api.app import create_app
from docuchat.api.watcher import FolderWatcher, snapshot
from docuchat.config import Settings


class Counter:
    def __init__(self, *results: bool) -> None:
        self.results = list(results) or [True]
        self.calls = 0

    def __call__(self) -> bool:
        self.calls += 1
        return self.results[min(self.calls, len(self.results)) - 1]


def make_watcher(root: Path, on_change: Counter) -> FolderWatcher:
    return FolderWatcher(root, 60.0, on_change)


def test_snapshot(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("bb")
    (tmp_path / ".oculto.txt").write_text("x")
    (tmp_path / "c.exe").write_text("x")
    snap = snapshot(tmp_path)
    assert sorted(snap) == ["a.txt", "sub/b.txt"]
    assert snap["sub/b.txt"][1] == 2
    assert snapshot(tmp_path / "no-existe") == {}


def test_espera_estabilidad(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    counter = Counter()
    watcher = make_watcher(tmp_path, counter)
    assert watcher.check() is False and counter.calls == 0
    assert watcher.check() is True and counter.calls == 1
    assert watcher.check() is False and counter.calls == 1


def test_cambio_durante_espera(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    counter = Counter()
    watcher = make_watcher(tmp_path, counter)
    watcher.check()
    (tmp_path / "a.txt").write_text("a más larga")
    assert watcher.check() is False and counter.calls == 0
    assert watcher.check() is True and counter.calls == 1


def test_ocupado_reintenta(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    counter = Counter(False, True)
    watcher = make_watcher(tmp_path, counter)
    watcher.check()
    assert watcher.check() is False and counter.calls == 1
    assert watcher.check() is True and counter.calls == 2
    assert watcher.check() is False and counter.calls == 2


def test_nuevo_y_borrado(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    counter = Counter()
    watcher = make_watcher(tmp_path, counter)
    watcher.check()
    watcher.check()
    (tmp_path / "b.md").write_text("# b")
    assert [watcher.check(), watcher.check()] == [False, True]
    (tmp_path / "b.md").unlink()
    assert [watcher.check(), watcher.check()] == [False, True]
    assert counter.calls == 3


def test_hilo(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    called = threading.Event()

    def on_change() -> bool:
        called.set()
        return True

    watcher = FolderWatcher(tmp_path, 0.01, on_change)
    watcher.start()
    first = watcher._thread  # noqa: SLF001
    watcher.start()
    assert watcher._thread is first  # noqa: SLF001
    try:
        assert called.wait(2)
        assert watcher.is_running
    finally:
        watcher.stop()
    assert not watcher.is_running


def test_services(api_settings: Settings, embedder: Any, chat: Any) -> None:
    assert create_app(api_settings, embedder=embedder, chat=chat).state.services.watcher is None
    on = api_settings.model_copy(update={"watch_enabled": True})
    services = create_app(on, embedder=embedder, chat=chat).state.services
    assert isinstance(services.watcher, FolderWatcher)
    assert not services.watcher.is_running
    block = threading.Event()
    embedder.block = block
    try:
        assert services.ingest_if_idle() is True
        assert services.ingest_if_idle() is False
    finally:
        block.set()
        latest = services.jobs.latest()
        assert latest is not None
        services.jobs.wait(latest.id)


def test_lifespan(api_settings: Settings, embedder: Any, chat: Any) -> None:
    on = api_settings.model_copy(update={"watch_enabled": True, "watch_interval": 60.0})
    app = create_app(on, embedder=embedder, chat=chat)
    watcher = app.state.services.watcher
    with TestClient(app):
        assert watcher.is_running
    assert not watcher.is_running


def test_serve_watch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import docuchat.cli as cli_mod

    apps: list[Any] = []
    monkeypatch.setattr("uvicorn.run", lambda app, host, port: apps.append(app))
    for key in list(os.environ):
        if key.startswith("DOCUCHAT_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(cli_mod.app, ["serve", "--watch"])
    assert result.exit_code == 0, result.output
    assert apps[0].state.services.watcher is not None
    assert "Vigilando" in result.output


def test_defaults(api_settings: Settings) -> None:
    assert api_settings.watch_enabled is False
    assert api_settings.watch_interval == 5.0
