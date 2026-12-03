# 092 · Rerank en el buscador y variante de evaluación
Fase: 9 · Depende de: 091

## Objetivo
Conectar el reranker al `Searcher`. El flujo pasa a ser RRF → `drop_adjacent` → los `rerank_candidates` primeros → rerank → `top_k`. Se añade la variante de evaluación `rerank`. Con `rerank_enabled=False` (por defecto), la búsqueda es idéntica a la actual.

## Archivos
- modificar: `src/docuchat/retrieval/searcher.py` (`Searcher.__init__`, `Searcher.search` y `build_searcher`)
- modificar: `src/docuchat/models.py` (solo un campo nuevo en `SearchResult`)
- modificar: `src/docuchat/api/routes_api.py` (solo una clave nueva en `result_to_dict`)
- modificar: `src/docuchat/evaluation/variants.py` (solo una entrada nueva en `VARIANTS`)
- crear: `tests/retrieval/test_rerank_searcher.py`

Son 4 archivos de `src/`, pero en tres de ellos solo cambia una línea.

## Interfaz
`models.py`, último campo de `SearchResult`:
```python
    rerank_score: float | None = None  # None: sin rerank
```

`searcher.py`:
```python
class Searcher:
    def __init__(
        self,
        store: VectorStore,
        embedder: Embedder,
        *,
        candidate_k: int,
        rrf_k: int,
        query_instruction: str,
        reranker: Reranker | None = None,
        rerank_candidates: int = 20,
    ) -> None: ...
```
`build_searcher(settings, embedder=None)` mantiene su firma.

`routes_api.py`, en `result_to_dict`, después de `"bm25_rank"`:
```python
        "rerank_score": result.rerank_score,
```

`variants.py`:
```python
VARIANTS: dict[str, dict[str, object]] = {
    "base": {},
    "rerank": {"rerank_enabled": True},
}
```

## Comportamiento
1. `Searcher.search(query, top_k, mode)`. Sin reranker (`self._reranker is None`), el resultado es **exactamente** el de ahora: mismos chunks, `rank`, `score`, `vector_rank` y `bm25_rank`, con `rerank_score=None`.
2. Con reranker:
   - a. Se calcula `candidates = drop_adjacent(ordered)` como ahora, **sin** cortar todavía a `top_k`.
   - b. `pool = candidates[: max(self._rerank_candidates, top_k)]`.
   - c. `scores = self._reranker.rerank(query, [c.text for c in pool])`.
   - d. Se ordena `pool` por puntuación descendente con un orden **estable**: a igual puntuación se mantiene el orden RRF. Se usa `sorted(range(len(pool)), key=lambda i: -scores[i])`.
   - e. `kept` son los `top_k` primeros. Cada `SearchResult` lleva su `rerank_score`, `rank` consecutivo desde 1 en el nuevo orden y `score` igual a la puntuación RRF de siempre de ese chunk. `vector_rank` y `bm25_rank` no cambian.
   - f. Si `rerank` lanza `RerankError`: `logger.warning("Reranker no disponible; uso el orden RRF: %s", e)` y el resultado es el mismo que sin reranker. Las respuestas no se rompen por un fallo del reranker. Cualquier otra excepción se propaga.
   - g. Con `query` vacía o `top_k <= 0` → `[]` como ahora, sin llamar al reranker.
   - h. Se aplica en los tres modos (`hybrid`, `vector` y `bm25`).
3. `logger = logging.getLogger(__name__)` al principio de `searcher.py`.
4. `build_searcher`: si `settings.rerank_enabled`, `reranker = make_reranker(settings)`; si no, `None`. Pasa también `rerank_candidates=settings.rerank_candidates`. `make_reranker` se importa en el módulo con `from docuchat.retrieval.reranker import Reranker, RerankError, make_reranker`, porque los tests lo parchean en `docuchat.retrieval.searcher.make_reranker`.
5. La evaluación no necesita más cambios: `variant_settings(base, "rerank")` activa `rerank_enabled` y `build_searcher` crea el reranker.

## Tests obligatorios
`tests/retrieval/test_rerank_searcher.py`. NO cambies los valores esperados.

Copia de `tests/retrieval/test_searcher.py` a este archivo `VOCAB`, `INSTR`, `KeywordEmbedder`, `mk` y `CORPUS` (no los importes de otro test). Fixture:
```python
@pytest.fixture()
def store(tmp_path: Path) -> VectorStore:
    st = VectorStore(tmp_path / "chroma", "chunks", "fake")
    st.add(CORPUS, KeywordEmbedder().embed([c.text for c in CORPUS]))
    return st

def searcher(store: VectorStore, reranker: Reranker | None = None, rerank_candidates: int = 20) -> Searcher:
    return Searcher(store, KeywordEmbedder(), candidate_k=20, rrf_k=60, query_instruction=INSTR,
                    reranker=reranker, rerank_candidates=rerank_candidates)

class FakeReranker:
    """Puntúa 1.0 los textos que contienen `prefer` y 0.0 el resto; guarda las llamadas."""

    def __init__(self, prefer: str = "cafetera", error: Exception | None = None) -> None:
        self.prefer = prefer
        self.error = error
        self.calls: list[list[str]] = []

    def rerank(self, query: str, texts: Sequence[str]) -> list[float]:
        self.calls.append(list(texts))
        if self.error is not None:
            raise self.error
        return [1.0 if self.prefer in t else 0.0 for t in texts]
```
Referencia, calculada con el código actual: `searcher(store).search("garantia", 4)` devuelve los ids `["a.pdf#p1#c1", "b.pdf#p3#c0", "c.md#p1#c0"]`. `a.pdf#p1#c0` se descarta por contiguo.

1. `test_sin_reranker_igual`: `searcher(store).search("garantia", 4)` da los ids de referencia, y todos los `rerank_score` son `None`.
2. `test_reordena`: con `FakeReranker()`, `search("garantia", 4)`:
   - ids `["b.pdf#p3#c0", "a.pdf#p1#c1", "c.md#p1#c0"]`;
   - `rank` `[1, 2, 3]`;
   - `rerank_score` `[1.0, 0.0, 0.0]`.
3. `test_score_rrf_se_conserva`: para cada chunk, el `score` con reranker es igual al `score` de ese mismo chunk sin reranker, y lo mismo con `vector_rank` y `bm25_rank`.
4. `test_pool`: con `rerank_candidates=2` y `top_k=1`, el reranker recibe una sola llamada con `["El contrato incluye garantia de dos años.", "La cafetera tiene garantia de tres años."]`, y el resultado es `["b.pdf#p3#c0"]`.
5. `test_pool_minimo_top_k`: con `rerank_candidates=1` y `top_k=3`, el reranker recibe 3 textos.
6. `test_empates_estables`: un reranker que devuelve `0.5` para todo da el mismo orden que la referencia.
7. `test_fallo_reranker` (con `caplog`): con `FakeReranker(error=RerankError("caído"))`:
   - el resultado es la referencia, con `rerank_score` `None`;
   - `caplog.text` contiene `"uso el orden RRF"`.
8. `test_otro_error_se_propaga`: con `FakeReranker(error=ValueError("x"))` → `pytest.raises(ValueError)`.
9. `test_consulta_vacia`: `search("  ", 4) == []` y el reranker no se llama.
10. `test_modo_bm25`: con `FakeReranker()`, `search("garantia", 4, SearchMode.BM25)` empieza por `"b.pdf#p3#c0"`.
11. `test_build_searcher_apagado`: con `monkeypatch.setattr("docuchat.retrieval.searcher.make_reranker", fake)` (un `fake` que cuenta llamadas), `build_searcher(Settings(data_dir=tmp_path), embedder=KeywordEmbedder())` no llama a `fake`. Borra antes las variables `DOCUCHAT_*` y haz `chdir` a `tmp_path`.
12. `test_build_searcher_encendido`: lo mismo con `Settings(data_dir=tmp_path, rerank_enabled=True)` → `fake` se llama 1 vez con esos `settings`.
13. `test_result_to_dict`: `result_to_dict(SearchResult(chunk=CORPUS[0], rank=1, score=0.1))["rerank_score"] is None`, y con `rerank_score=0.7` vale `0.7`.
14. `test_variante_rerank`: `VARIANTS["rerank"] == {"rerank_enabled": True}`, `parse_variants("base,rerank") == ["base", "rerank"]` y `variant_settings(Settings(), "rerank").rerank_enabled is True`.

Además, **todos** los tests actuales siguen pasando sin tocarlos (en especial `tests/retrieval/test_searcher.py`, `tests/api/` y `tests/evaluation/test_variants.py`). Ojo: el test 1 de `test_variants.py` (spec 084) comprueba `VARIANTS == {"base": {}}` y va a fallar. **No lo cambies tú:** el cerebro autoriza aquí ese único cambio. Sustituye su aserción por `assert VARIANTS["base"] == {}` y anótalo en el informe.

## Aceptación
- [ ] `uv run pytest -q tests/retrieval/test_rerank_searcher.py` → 14 passed
- [ ] `uv run pytest -q` pasa entero (600 + 14 = 614)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `git diff tests/` solo muestra el test nuevo y la línea autorizada de `test_variants.py`

## Fuera de alcance
No cambies el CLI (`format_result`) ni la web. No actives el rerank por defecto: lo decide el humano en la puerta H3. No regeneres `eval/results.md`.
