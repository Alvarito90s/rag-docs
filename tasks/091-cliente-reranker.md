# 091 · Cliente del reranker
Fase: 9 · Depende de: 090 y la puerta H2 (que deja `tests/fixtures/rerank_response.json`)

## Objetivo
Un cliente que manda una pregunta y una lista de textos a `POST /v1/rerank` de oMLX y devuelve una puntuación por texto, en el mismo orden de entrada. Usa `httpx`, porque la librería `openai` no tiene endpoint de rerank.

## Archivos
- crear: `src/docuchat/retrieval/reranker.py`
- crear: `tests/retrieval/test_reranker.py`
- usar (no crear): `tests/fixtures/rerank_response.json`, que guardó el humano en H2. **Si no existe, para y explícalo en "Bloqueos".**

## Esquema de la API (leído del código de oMLX: `omlx/api/rerank_models.py` y `omlx/server.py`)
Petición:
```json
{"model": "<id>", "query": "<texto>", "documents": ["<texto>", "..."],
 "instruction": "<opcional; lo usan los Qwen3-Reranker>", "return_documents": false}
```
Respuesta:
```json
{"id": "rerank-1a2b3c4d", "model": "<id>",
 "results": [{"index": 2, "relevance_score": 0.93, "document": null},
             {"index": 0, "relevance_score": 0.41, "document": null}],
 "usage": {"total_tokens": 42}}
```
- `results` viene ordenado por puntuación descendente. `index` es la posición en `documents`.
- Sin `top_n`, devuelve todos los documentos. No mandamos `top_n`.
- Autenticación: cabecera `Authorization: Bearer <clave>`. Es la misma clave que `llm_api_key`.

## Interfaz
```python
from collections.abc import Sequence
from typing import Protocol

import httpx

from docuchat.config import Settings
from docuchat.env_check import MISSING_API_KEY


class RerankError(RuntimeError):
    """Fallo al reordenar: conexión, respuesta HTTP de error o respuesta mal formada."""


class Reranker(Protocol):
    """Cualquier cosa que puntúe textos frente a una pregunta."""

    def rerank(self, query: str, texts: Sequence[str]) -> list[float]: ...


class HttpReranker:
    """Reranker contra POST {base_url}/rerank (oMLX)."""

    def __init__(
        self, client: httpx.Client, model: str, *, instruction: str, max_retries: int
    ) -> None: ...

    @property
    def model(self) -> str:
        """Id del modelo de rerank."""

    def rerank(self, query: str, texts: Sequence[str]) -> list[float]:
        """Una puntuación por texto, en el orden de entrada; RerankError si algo falla."""


def make_reranker(
    settings: Settings, transport: httpx.BaseTransport | None = None
) -> HttpReranker:
    """HttpReranker con base_url, clave, timeout, reintentos, modelo e instrucción de settings."""
```

## Comportamiento
1. `rerank(query, texts)`:
   - Si `texts` está vacío → `[]`, sin hacer ninguna petición.
   - Cuerpo: `{"model": model, "query": query, "documents": list(texts), "return_documents": False}`, más `"instruction": instruction` solo si `instruction` no es `""`.
   - Petición: `client.post("rerank", json=cuerpo)`. Sin barra inicial: con `base_url="http://h/v1"` queda `http://h/v1/rerank`. Está comprobado con httpx 0.28.
2. Reintentos: hasta `max_retries + 1` intentos, **solo** ante `httpx.TransportError` (conexión o timeout), sin esperas entre intentos. Si se agotan → `RerankError(f"Error de conexión con el reranker: {type(e).__name__}: {e}")` encadenado con `from e`. Una respuesta HTTP de error no se reintenta.
3. Si `response.status_code >= 400` → `RerankError(f"El reranker respondió {status}: {response.text[:200]}")`.
4. Lectura de la respuesta:
   - `response.json()` lanza `ValueError` → `RerankError("La respuesta del reranker no es JSON")`.
   - `results = data.get("results")` si `data` es un `dict`. Si no es una lista → `RerankError("La respuesta del reranker no tiene 'results'")`.
   - Para cada elemento: `index` tiene que ser un `int` (y no un `bool`) con `0 <= index < len(texts)`, y `relevance_score` un `int` o `float` (y no un `bool`). Si no → `RerankError(f"Resultado de rerank inválido: {item!r}")`.
   - Un `index` repetido → `RerankError(f"Índice repetido en el rerank: {index}")`.
   - Si al final no hay una puntuación por texto → `RerankError(f"Se esperaban {len(texts)} puntuaciones y llegaron {n}")`.
   - Devuelve `[float(score) for score in puntuaciones ordenadas por index]`.
5. `make_reranker(settings, transport=None)`: crea `httpx.Client(base_url=settings.rerank_base_url, timeout=settings.request_timeout, headers={"Authorization": f"Bearer {settings.llm_api_key or MISSING_API_KEY}"}, transport=transport)` y devuelve `HttpReranker(client, settings.rerank_model, instruction=settings.rerank_instruction, max_retries=settings.request_max_retries)`.

## Referencia de librerías (httpx 0.28, comprobado)
```python
import httpx

def handler(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)          # cuerpo enviado
    return httpx.Response(200, json={...})      # o httpx.Response(401, text="...")
    # raise httpx.ConnectError("boom", request=request)  # simula fallo de conexión

client = httpx.Client(base_url="http://test/v1", transport=httpx.MockTransport(handler))
response = client.post("rerank", json={"a": 1})   # → POST http://test/v1/rerank
response.status_code, response.json(), response.text
# httpx.ConnectError y httpx.TimeoutException son subclases de httpx.TransportError
```

## Tests obligatorios
`tests/retrieval/test_reranker.py`. NO cambies los valores esperados. Los tests no llaman a oMLX: usa `httpx.MockTransport`.
```python
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "rerank_response.json"

def make(handler, *, instruction: str = "I", max_retries: int = 0) -> HttpReranker:
    client = httpx.Client(base_url="http://test/v1", transport=httpx.MockTransport(handler))
    return HttpReranker(client, "m", instruction=instruction, max_retries=max_retries)
```
1. `test_orden_de_entrada`: el handler devuelve `{"results": [{"index": 1, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.2}]}` → `make(h).rerank("q", ["a", "b"]) == [0.2, 0.9]`.
2. `test_peticion`: el handler guarda la petición. Se cumple que:
   - el método es `"POST"`;
   - `str(request.url) == "http://test/v1/rerank"`;
   - `json.loads(request.content) == {"model": "m", "query": "q", "documents": ["a", "b"], "instruction": "I", "return_documents": False}`.
3. `test_sin_instruccion`: con `instruction=""`, el cuerpo enviado no tiene la clave `"instruction"`.
4. `test_lista_vacia`: `rerank("q", []) == []` y el handler no se llama.
5. `test_error_http`: el handler devuelve `httpx.Response(401, text="API key required")` → `RerankError` cuyo mensaje empieza por `"El reranker respondió 401"`, y el handler se ha llamado 1 vez (sin reintentos).
6. `test_no_json`: `httpx.Response(200, text="hola")` → `RerankError("La respuesta del reranker no es JSON")`.
7. `test_falta_puntuacion`: `results` con solo el índice 0 para `["a", "b"]` → `RerankError` con el mensaje `"Se esperaban 2 puntuaciones y llegaron 1"`.
8. `test_resultado_invalido` (parametrizado, 4 casos de `results` para `["a", "b"]`, todos → `RerankError`):
   - `[{"index": 5, "relevance_score": 0.1}, {"index": 0, "relevance_score": 0.2}]`;
   - `[{"index": 0, "relevance_score": 0.1}, {"index": 0, "relevance_score": 0.2}]`;
   - `[{"index": 0, "relevance_score": "alto"}, {"index": 1, "relevance_score": 0.2}]`;
   - `{"no": "lista"}` como valor de `results`.
9. `test_reintenta_conexion`: el handler lanza `httpx.ConnectError` la primera vez y responde bien la segunda. Con `max_retries=1`, `rerank` devuelve las puntuaciones y el handler se ha llamado 2 veces.
10. `test_agota_reintentos`: el handler siempre lanza `httpx.ConnectError`. Con `max_retries=2` → `RerankError` cuyo mensaje empieza por `"Error de conexión con el reranker: ConnectError"`, y el handler se ha llamado 3 veces.
11. `test_respuesta_real_de_omlx`: el handler devuelve `httpx.Response(200, content=FIXTURE.read_bytes(), headers={"content-type": "application/json"})`. Entonces `make(h).rerank("¿Cuánto dura la garantía?", ["La garantía es de 2 años.", "El envío es gratuito."])` devuelve 2 puntuaciones y la primera es mayor que la segunda. Comprueba que el modelo real puntúa más alto el texto relevante.
12. `test_make_reranker`: con `Settings(rerank_base_url="http://rr/v1", rerank_model="R", llm_api_key="k")` y un `MockTransport` que guarda la petición, `r = make_reranker(settings, transport=t)`:
    - `r.model == "R"`;
    - después de `r.rerank("q", ["a"])` (el handler responde `[{"index": 0, "relevance_score": 1.0}]`), la URL es `"http://rr/v1/rerank"` y `request.headers["authorization"] == "Bearer k"`.

    Borra antes las variables `DOCUCHAT_*` y haz `monkeypatch.chdir(tmp_path)`.

Total: 11 + 4 = **15 tests**.

## Aceptación
- [ ] `ls tests/fixtures/rerank_response.json` → existe (de H2)
- [ ] `uv run pytest -q tests/retrieval/test_reranker.py` → 15 passed
- [ ] `uv run pytest -q` pasa entero (585 + 15 = 600)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores

## Fuera de alcance
No conectes el reranker al buscador (092). No mandes `top_n`. No toques `tests/fixtures/rerank_response.json`. No uses la librería `openai` para esto.
