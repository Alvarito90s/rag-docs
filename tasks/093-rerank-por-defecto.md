# 093 · Rerank activado por defecto (decisión H3)
Fase: 9 · Depende de: 092 y la puerta H3 · Va después de la 100 y antes de la 101

## Objetivo
En la puerta H3, el humano decidió activar el reranker por defecto con **10 candidatos**. Es la opción que cumple los dos criterios:
- Hit@1 híbrido de 0.643 a 0.771 (chunk 800, eval v2);
- unos +0.23 s por búsqueda.

Con 20 candidatos se llegaba a 0.814, pero con +0.44 s.

Cambiar el valor por defecto tiene dos efectos secundarios que esta spec resuelve:
1. **Los tests llamarían al reranker real.** Con `rerank_enabled=True` por defecto, todo test que haga `build_searcher` con `Settings()` por defecto y busque llama a oMLX. El cerebro lo ha medido: 3488 llamadas a `/rerank` en una ejecución de la suite. Eso incumple la regla 3. Un fixture `autouse` en `tests/conftest.py` lo impide.
2. **La variante `base` de la evaluación pasa a llevar rerank.** Para seguir pudiendo comparar sin él, se añade la variante `sin_rerank`.

## Archivos
- modificar: `src/docuchat/config.py` (solo los valores por defecto de `rerank_enabled` y `rerank_candidates`)
- modificar: `src/docuchat/evaluation/variants.py` (solo una entrada nueva en `VARIANTS`)
- modificar: `tests/conftest.py` (solo el fixture nuevo)
- modificar (solo lo autorizado abajo): `tests/test_rerank_config.py`, `tests/test_env_check.py` y `tests/retrieval/test_rerank_searcher.py`
- crear: `tests/test_rerank_default.py`

## Interfaz
`config.py`:
```python
    rerank_enabled: bool = True                                # antes False (decisión H3)
    rerank_candidates: int = Field(default=10, gt=0)           # antes 20 (decisión H3)
```
`variants.py`:
```python
VARIANTS: dict[str, dict[str, object]] = {
    "base": {},
    "rerank": {"rerank_enabled": True},
    "sin_rerank": {"rerank_enabled": False},
}
```
`tests/conftest.py`, después del fixture `settings`:
```python
@pytest.fixture(autouse=True)
def _sin_reranker_real(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regla 3: ningún test llama al reranker real; build_searcher recibe None."""
    monkeypatch.setattr(
        "docuchat.retrieval.searcher.make_reranker", lambda settings, transport=None: None
    )
```
Los tests que necesitan otro `make_reranker` (los 11 y 12 de la 092) lo parchean dentro del propio test. Ese `setattr` va después del `autouse` y lo sustituye. `tests/retrieval/test_reranker.py` importa `make_reranker` de `docuchat.retrieval.reranker` y no le afecta.

## Comportamiento
1. Con `Settings()` por defecto: `rerank_enabled is True` y `rerank_candidates == 10`. `_check_rerank` (`rerank_candidates >= top_k`) se sigue cumpliendo con `top_k=5`.
2. `DOCUCHAT_RERANK_ENABLED=false` lo desactiva (pydantic-settings, sin código nuevo).
3. Si oMLX no tiene el modelo de rerank, la búsqueda sigue funcionando con el orden RRF y un aviso en el log (092, punto f), y `check_env` lo marca como `[FAIL] rerank_model`. No cambies ese comportamiento.
4. Nada más cambia en `src/`.

## Cambios autorizados en tests existentes
Solo estos. No cambies ningún otro valor esperado.
- `tests/test_rerank_config.py`:
  - `test_defaults`: `assert s.rerank_enabled is True` y `assert s.rerank_candidates == 10`;
  - `test_run_checks_rerank_apagado`: `Settings()` → `Settings(rerank_enabled=False)`.
- `tests/test_env_check.py`: en `test_run_checks_all_ok` y `test_run_checks_partial_failure`, `Settings()` → `Settings(rerank_enabled=False)`. Comprueban las 4 comprobaciones sin rerank.
- `tests/retrieval/test_rerank_searcher.py`: en `test_build_searcher_apagado`, `Settings(data_dir=tmp_path)` → `Settings(data_dir=tmp_path, rerank_enabled=False)`.

## Tests obligatorios nuevos
`tests/test_rerank_default.py`. NO cambies los valores esperados. Usa el fixture `settings` de `tests/conftest.py` (borra `DOCUCHAT_*` y hace `chdir`) y llama a `get_settings.cache_clear()` donde uses `get_settings()`.
1. `test_activado_por_defecto(settings)`: `settings.rerank_enabled is True` y `settings.rerank_candidates == 10`.
2. `test_desactivable_por_entorno(settings, monkeypatch)`: con `monkeypatch.setenv("DOCUCHAT_RERANK_ENABLED", "false")` y `get_settings.cache_clear()`, `get_settings().rerank_enabled is False`. Limpia la caché también al final.
3. `test_tests_sin_reranker_real(settings)`: con un embedder falso mínimo (una clase con `embed` que devuelve `[[1.0, 0.0, 0.5]] * len(texts)`), `build_searcher(settings, embedder=...)._reranker is None`. Demuestra que el fixture `autouse` funciona aunque el valor por defecto sea `True`.
4. `test_variante_sin_rerank(settings)`:
   - `VARIANTS["sin_rerank"] == {"rerank_enabled": False}`;
   - `variant_settings(settings, "sin_rerank").rerank_enabled is False`;
   - `variant_settings(settings, "base").rerank_enabled is True`;
   - `parse_variants("sin_rerank,base") == ["sin_rerank", "base"]`.

## Aceptación
- [ ] `uv run pytest -q tests/test_rerank_default.py` → 4 passed
- [ ] `uv run pytest -q` pasa entero (635 + 4 = 639, con la 100 ya hecha)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `git diff tests/` solo muestra el fixture de `conftest.py`, los 5 cambios autorizados y el test nuevo
- [ ] En `docs/STATE.md`, "Qué falta" anota: el rerank está activo por defecto (10 candidatos) y, para comparar sin él, `--variants sin_rerank`.

## Fuera de alcance
No toques el buscador, el cliente del reranker, la CLI ni la API. No regeneres `eval/results.md`. No cambies el README (fase 13).
