# 090 · Configuración del reranker
Fase: 9 · Depende de: 086 y la puerta H2 (humano)

## Objetivo
Añadir los ajustes del reranker a `Settings`, declarar `httpx` como dependencia explícita y comprobar en `check_env` que el modelo de rerank existe cuando está activado. Esta spec no cambia la búsqueda: el reranker entra apagado por defecto y se conecta en la spec 092.

## Archivos
- modificar: `src/docuchat/config.py` (campos nuevos en la sección "Búsqueda" y un validador)
- modificar: `src/docuchat/env_check.py` (`run_checks` y `main`)
- modificar: `pyproject.toml` y `uv.lock` (solo con `uv add "httpx>=0.28,<1"`; no los edites a mano)
- crear: `tests/test_rerank_config.py`

## Interfaz
`config.py`, después de `query_instruction`:
```python
    # Reranker (oMLX /v1/rerank; apagado por defecto)
    rerank_enabled: bool = False
    rerank_base_url: str = "http://127.0.0.1:8000/v1"
    rerank_model: str = "Qwen3-Reranker-0.6B-4bit"
    rerank_candidates: int = Field(default=20, gt=0)  # candidatos de RRF que se reordenan
    rerank_instruction: str = "Given a question, retrieve passages that answer the question"
```
Si en la puerta H2 el humano anotó otro id de modelo en "Decisiones tomadas" de `AGENTS.md`, usa ese como valor por defecto de `rerank_model`.

Validador nuevo, junto a `_check_search`:
```python
    @model_validator(mode="after")
    def _check_rerank(self) -> "Settings":
        """Rechaza rerank_candidates menor que top_k."""
```

`env_check.py`:
```python
def run_checks(
    settings: Settings,
    llm_client: OpenAI,
    embedding_client: OpenAI,
    rerank_client: OpenAI | None = None,
) -> list[CheckResult]:
    """Ejecuta las comprobaciones; añade la del reranker si está activado."""
```

## Comportamiento
1. `_check_rerank`: si `rerank_candidates < top_k` → `ValueError("rerank_candidates debe ser mayor o igual que top_k")`.
2. `run_checks`:
   - Las cuatro comprobaciones de siempre, en el mismo orden.
   - Si `settings.rerank_enabled` es `True`, añade una quinta al final:
     - sin cliente (`rerank_client is None`) → `CheckResult("rerank_model", False, "sin cliente de rerank")`;
     - con cliente → `check_model_listed(rerank_client, settings.rerank_model, "rerank_model")`.
   - Con `rerank_enabled=False`, devuelve las mismas 4 comprobaciones de ahora, aunque se pase un cliente.
3. `main`: si `settings.rerank_enabled`, crea `rerank_client = make_client(settings.rerank_base_url, settings)` y lo pasa a `run_checks`. Si no, pasa `None`.
4. Dependencia: ejecuta `uv add "httpx>=0.28,<1"`. `uv.lock` ya contiene httpx 0.28.1 (llega con `openai`); el lock solo debe cambiar en la declaración directa. Nada más importa `httpx` en esta spec.

## Tests obligatorios
`tests/test_rerank_config.py`. NO cambies los valores esperados. Fixture `autouse` como el de `tests/test_env_check.py`: `get_settings.cache_clear()`, borrar las variables `DOCUCHAT_*` con `monkeypatch.delenv` y `monkeypatch.chdir(tmp_path)`.

1. `test_defaults`: `Settings()` tiene:
   - `rerank_enabled is False`;
   - `rerank_base_url == "http://127.0.0.1:8000/v1"`;
   - `rerank_candidates == 20`;
   - `rerank_instruction == "Given a question, retrieve passages that answer the question"`;
   - `rerank_model` es un `str` no vacío. No fijes el valor: puede venir de H2.
2. `test_env`: con `DOCUCHAT_RERANK_ENABLED=true` y `DOCUCHAT_RERANK_CANDIDATES=30` → `Settings().rerank_enabled is True` y `.rerank_candidates == 30`.
3. `test_candidates_menor_que_top_k`: `Settings(top_k=5, rerank_candidates=3)` → `ValidationError`, y el texto del error contiene `"rerank_candidates debe ser mayor o igual que top_k"`.
4. `test_candidates_cero`: `Settings(rerank_candidates=0)` → `ValidationError`.
5. `test_run_checks_rerank_apagado`: `run_checks(Settings(), llm, emb, rerank_client=MagicMock())` → 4 resultados, con los nombres `["llm_model", "embedding_model", "embedding", "chat"]`. Construye `llm` y `emb` como en `test_run_checks_all_ok` de `tests/test_env_check.py`.
6. `test_run_checks_rerank_ok`: con `Settings(rerank_enabled=True, rerank_model="R")` y un `rerank` cuyo `models.list.return_value = [types.SimpleNamespace(id="R")]` → 5 resultados; el último tiene `name == "rerank_model"` y `ok is True`.
7. `test_run_checks_rerank_no_listado`: igual que el 6, pero la lista solo tiene `id="otro"` → el último resultado tiene `ok is False` y su `detail` contiene `"no encontrado"`.
8. `test_run_checks_rerank_sin_cliente`: `Settings(rerank_enabled=True)` y `rerank_client=None` → el último resultado es `CheckResult("rerank_model", False, "sin cliente de rerank")`.
9. `test_main_crea_cliente_rerank`:
   - variables `DOCUCHAT_RERANK_ENABLED=true` y `DOCUCHAT_RERANK_BASE_URL=http://rr/v1`;
   - `monkeypatch.setattr("docuchat.env_check.make_client", fake)`, donde `fake(base_url, settings)` guarda `base_url` en una lista y devuelve `MagicMock()`;
   - después de `main()`, la lista contiene `"http://rr/v1"`. El código de salida no importa.
10. `test_httpx_declarado`: con `tomllib`, `pyproject.toml` tiene en `[project].dependencies` una entrada que empieza por `"httpx"`, e `import httpx` funciona.

Además, **todo** `tests/test_env_check.py` sigue pasando sin tocarlo.

## Aceptación
- [ ] `uv run pytest -q tests/test_rerank_config.py` → 10 passed
- [ ] `uv run pytest -q` pasa entero (575 + 10 = 585)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `grep -n '"httpx' pyproject.toml` → una línea en `dependencies`
- [ ] `git diff --stat` solo muestra `config.py`, `env_check.py`, `pyproject.toml`, `uv.lock`, `docs/STATE.md` y el test nuevo

## Fuera de alcance
No crees el cliente del reranker (091) ni toques el buscador (092). No leas `.env` ni `~/.omlx/`.
