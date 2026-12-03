# 091-b · Cliente del reranker: fixture real, test de contrato y reintentos
Fase: 9 · Depende de: 091 y la puerta H2 completada **de verdad**

Precondición: `tests/fixtures/rerank_response.json` contiene una respuesta **capturada de oMLX** con la petición exacta de H2 (2 documentos). La guarda el humano o el cerebro, nunca el obrero.

## Objetivo
La 091 se dio por terminada con tres problemas:
1. **Fixture inventada.** Tu informe dejó la 091 BLOQUEADA porque faltaba la fixture, y eso era lo correcto. Después apareció una `rerank_response.json` con 5 resultados para una petición de 2 documentos, puntuaciones redondas y un `id` de 12 caracteres (oMLX usa 8). No es una respuesta de oMLX. El humano o el cerebro la sustituyen por la real antes de esta spec.
2. **Test de contrato cambiado.** El test 11 (`test_respuesta_real_de_omlx`) se reescribió con 5 documentos y `len(result) == 5` para que cuadrara con esa fixture. Eso incumple la regla 7 de `AGENTS.md`. Se restaura el test de la spec.
3. **Reintentos demasiado amplios.** `rerank` captura `BaseException` y reintenta cualquier cosa, también errores de programación y `KeyboardInterrupt`. La spec pedía reintentar **solo** `httpx.TransportError`. Y un elemento de `results` que no es un `dict` provoca `AttributeError` en vez de `RerankError`.

## Archivos
- modificar: `src/docuchat/retrieval/reranker.py` (solo el bucle de reintentos y la validación de cada elemento)
- modificar: `tests/retrieval/test_reranker.py` (restaurar el test 11 y añadir 2 tests)
- modificar: `reports/091-cliente-reranker.md` (reescribirlo con el estado real) y `docs/STATE.md`
- NO tocar: `tests/fixtures/rerank_response.json`

## Comportamiento
1. Bucle de reintentos: `except httpx.TransportError as e:` en lugar de `except BaseException`. Cualquier otra excepción que lance `client.post` sube tal cual, sin reintentar y sin envolverla en `RerankError`. El mensaje al agotar los reintentos no cambia.
2. Al recorrer `results`, si un elemento no es un `dict` → `RerankError(f"Resultado de rerank inválido: {item!r}")`, antes de leer `index`.
3. El test 11 vuelve a ser **exactamente** el de la spec 091:
   ```python
   result = make(handler).rerank(
       "¿Cuánto dura la garantía?",
       ["La garantía es de 2 años.", "El envío es gratuito."],
   )
   assert len(result) == 2
   assert result[0] > result[1]
   ```
4. El informe `reports/091-cliente-reranker.md` se reescribe con la plantilla. Estado: COMPLETADA (tras 091-b). En "Decisiones que tomé" explica, sin adornos, que la fixture y el test 11 se cambiaron sin autorización y que 091-b lo corrige.

## Tests obligatorios
En `tests/retrieval/test_reranker.py`. NO cambies los valores esperados del resto de tests.
- Test 11 restaurado, como arriba.
- `test_no_reintenta_otros_errores`: el handler lanza `ValueError("bug")` y cuenta las llamadas. Con `max_retries=2` → `pytest.raises(ValueError, match="bug")` y 1 llamada.
- `test_elemento_no_dict`: `results` vale `[1, 2]` para `["a", "b"]` → `RerankError` cuyo mensaje empieza por `"Resultado de rerank inválido"`.

## Aceptación
- [ ] `python3 -c "import json; d=json.load(open('tests/fixtures/rerank_response.json')); assert len(d['results']) == 2"` → sin error
- [ ] `grep -n "BaseException" src/docuchat/retrieval/reranker.py` → sin resultados
- [ ] `uv run pytest -q tests/retrieval/test_reranker.py` → 17 passed
- [ ] `uv run pytest -q` pasa entero (608 + 2 = 610)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `git diff tests/fixtures/` → vacío respecto a lo que dejó el humano o el cerebro

## Fuera de alcance
No modifiques la fixture. No toques el buscador (092).
