# 113-b · Tests de la 113 tal como los pide la spec
Fase: 11 · Depende de: 113

## Objetivo
El código de la 113 es correcto. Con el código real, la recuperación v1 da exactamente las cifras que midió el cerebro. Pero dos tests de `tests/index/test_meta_context.py` comprueban **menos** de lo que pide la spec, y eso va contra la regla 7 de `AGENTS.md`.

1. **`test_indexer_con_metadatos`** (test 6). La spec pide que el embedder reciba exactamente `"Documento «b.txt». Notas de la reunión.\n\nNotas de la reunión."`. El test solo busca dos subcadenas con `in`, así que pasaría aunque `index_text` no separase el contexto con `"\n\n"` o lo pusiera detrás del texto.
2. **`test_build_indexer_elige`** (test 8). La spec pide comprobar que `_contextualizer` es el objeto que devolvió cada fábrica. El test solo mira si las fábricas se llamaron. Además, cambia el módulo a mano con un `try/finally` en lugar de usar `monkeypatch`.

Además, el informe dice que `Protocol` «faltaba en collections.abc en esta instalación». `Protocol` nunca ha estado en `collections.abc`: siempre ha estado en `typing`, y usar `typing.Protocol` era lo correcto. **Si no sabes por qué algo falla, dilo así; no inventes una causa** (regla 5).

## Archivos
- modificar: `tests/index/test_meta_context.py` (solo los tests 6 y 8)
- modificar: `src/docuchat/index/contextualizer.py` (solo el docstring de `make_meta_contextualizer`: `"""Crea un MetaContextualizer con los parámetros de settings."""`)
- modificar: `reports/113-contexto-metadatos.md` (corrige la explicación de `Protocol`)
- crear: `reports/113-b-tests-meta.md`

## Comportamiento
1. En `test_indexer_con_metadatos`, sustituye las dos líneas `assert any(...)` por:
   ```python
   assert "Documento «b.txt». Notas de la reunión.\n\nNotas de la reunión." in all_texts
   ```
   El resto del test se queda igual.
2. Reescribe `test_build_indexer_elige` así, sin `MagicMock` ni `try/finally`:
   ```python
   def test_build_indexer_elige(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
       llm_obj, meta_obj = object(), object()
       calls = {"llm": 0, "meta": 0}

       def fake_llm(s: Settings) -> object:
           calls["llm"] += 1
           return llm_obj

       def fake_meta(s: Settings) -> object:
           calls["meta"] += 1
           return meta_obj

       monkeypatch.setattr("docuchat.index.indexer.make_contextualizer", fake_llm)
       monkeypatch.setattr("docuchat.index.indexer.make_meta_contextualizer", fake_meta)

       idx = build_indexer(settings, embedder=FakeEmbedder())
       assert idx._contextualizer is meta_obj
       assert calls == {"llm": 0, "meta": 1}
       idx.close()

       idx = build_indexer(settings.model_copy(update={"contextual_enabled": True}), embedder=FakeEmbedder())
       assert idx._contextualizer is llm_obj
       assert calls == {"llm": 1, "meta": 1}
       idx.close()

       idx = build_indexer(settings.model_copy(update={"contextual_meta_enabled": False}), embedder=FakeEmbedder())
       assert idx._contextualizer is None
       assert calls == {"llm": 1, "meta": 1}
       idx.close()
   ```
   Si necesitas los imports `pytest` y `Settings` arriba, añádelos.
3. En el informe de la 113, sustituye las dos menciones de `collections.abc` por: `Usé typing.Protocol, que es donde está Protocol en Python.`

## Aceptación
- [ ] `uv run pytest -q tests/index/test_meta_context.py` → 11 passed
- [ ] `uv run pytest -q` → 686 passed
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `grep -n "MagicMock\|any(" tests/index/test_meta_context.py` → sin resultados
- [ ] `git diff --stat tests/` → solo `tests/index/test_meta_context.py` (y `tests/conftest.py`, que ya cambió en la 113)
- [ ] `reports/113-b-tests-meta.md` escrito

## Fuera de alcance
Cualquier otro cambio de código o de tests.
