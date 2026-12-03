# 110 · Campo `context` en los chunks e `index_text`
Fase: 11 · Depende de: 103-b

## Objetivo
Preparar el retrieval contextual. Cada chunk puede llevar un `context`: una o dos frases que lo sitúan en su documento, como «Fragmento del manual del hervidor Termia K1, sección de uso diario.». Lo generará el LLM en la 111 y la 112.

En esta spec se añade el campo y se usa para **buscar**:
- el embedding, FTS y el reranker reciben `index_text(chunk)`, que es `context + "\n\n" + text`;
- lo que ve el usuario y el LLM al responder sigue siendo `text`.

Con `context` vacío, que es lo único que existe tras esta spec, todo es **idéntico** a ahora: no cambia ningún valor esperado de ningún test.

## Archivos
- modificar: `src/docuchat/models.py` (campo nuevo en `Chunk` y la función `index_text`)
- modificar: `src/docuchat/index/vector_store.py` (`chunk_to_metadata` y `chunk_from_record`)
- modificar: `src/docuchat/index/fts.py` (solo `FtsIndex.add`)
- modificar: `src/docuchat/index/indexer.py` (solo la línea del embedding)
- modificar: `src/docuchat/retrieval/searcher.py` (solo la línea del rerank)
- crear: `tests/test_index_text.py`

## Interfaz
`models.py`, último campo de `Chunk`:
```python
    context: str = ""  # frases que sitúan el chunk en su documento (retrieval contextual)
```
`models.py`, después de `make_chunk_id`:
```python
def index_text(chunk: Chunk) -> str:
    """Texto que se indexa: context + "\\n\\n" + text, o solo text si context está vacío."""
```

## Comportamiento
1. `index_text(chunk)`: si `chunk.context.strip() == ""` → `chunk.text`, exactamente. Si no → `f"{chunk.context.strip()}\n\n{chunk.text}"`.
2. `chunk_to_metadata`: añade la clave `"context": chunk.context`. Chroma acepta `""`, igual que con `heading`.
3. `chunk_from_record`: `context=str(metadata.get("context") or "")`. Un índice creado antes de esta spec no tiene la clave y debe leerse con `context=""`, sin error.
4. Chroma sigue guardando `documents=[c.text ...]`: el documento es el texto que se muestra, **sin** contexto.
5. Usan `index_text` en lugar de `.text`:
   - `FtsIndex.add` tokeniza `index_text(c)`;
   - en `Indexer.index_folder`, `self._embedder.embed([index_text(c) for c in chunks])`;
   - en `Searcher.search`, `self._reranker.rerank(query, [index_text(c) for c in pool])`.

   Así, los tres buscadores (vectorial, léxico y reranker) ven el contexto. El cerebro lo midió con un prototipo: Hit@1 híbrido con rerank de 0.771 a 0.900 en la eval v2.
6. Nada más cambia: `SearchResult`, la API, la CLI, los prompts y las citas usan `chunk.text` como hasta ahora.

## Tests obligatorios
`tests/test_index_text.py`. NO cambies los valores esperados.
```python
def mk(text: str = "Llena el depósito.", context: str = "", position: int = 0) -> Chunk:
    return Chunk(chunk_id=make_chunk_id("k1.pdf", 2, position), source="k1.pdf",
                 doc_sha256="a" * 64, page=2, position=position, text=text, context=context)
```
1. `test_index_text_sin_contexto`: `index_text(mk()) == "Llena el depósito."`, y también con `context="   "`.
2. `test_index_text_con_contexto`: `index_text(mk(context=" Manual del Termia K1. ")) == "Manual del Termia K1.\n\nLlena el depósito."`.
3. `test_por_defecto_vacio`: `Chunk(...)` sin `context` → `context == ""`.
4. `test_metadatos_ida_y_vuelta` (`tmp_path`): con `VectorStore(tmp_path / "c", "chunks", "fake")`, se añade `mk(context="Manual del Termia K1.")` con `[[1.0, 0.0, 0.5]]`:
   - `store.get_chunks([id])[0].context == "Manual del Termia K1."`;
   - `.text == "Llena el depósito."`.
5. `test_indice_antiguo_sin_clave`: `chunk_from_record("x#p1#c0", "hola", {"source": "x", "doc_sha256": "a" * 64, "page": "1", "position": "0", "heading": ""}).context == ""`.
6. `test_fts_busca_en_el_contexto` (`tmp_path`): `FtsIndex` con `mk(context="Manual del Termia K1.")`:
   - `fts.search("termia", 5)` devuelve el id de ese chunk;
   - `fts.search("deposito", 5)` también.
7. `test_reranker_recibe_index_text` (`tmp_path`):
   - Un `VectorStore` y un `FtsIndex` con `mk(context="Manual del Termia K1.")` y `mk(text="Otro texto distinto.", position=1)`, con embeddings `[[1.0, 0.0, 0.5], [0.0, 1.0, 0.5]]`.
   - Un reranker falso que guarda los textos recibidos y devuelve `[0.0] * len(texts)`.
   - `Searcher(store, embedder_falso, fts=fts, candidate_k=20, rrf_k=60, query_instruction="", reranker=falso, rerank_candidates=10).search("deposito termia", 5, SearchMode.BM25)`.
   - Los textos recibidos contienen `"Manual del Termia K1.\n\nLlena el depósito."`.
   - El `SearchResult` de ese chunk tiene `chunk.text == "Llena el depósito."`.
8. `test_embedder_recibe_index_text` (`tmp_path`):
   - Un `Indexer` con un embedder falso que guarda los textos, y `monkeypatch.setattr("docuchat.index.indexer.chunk_document", lambda doc, cs, co: [mk(context="Manual del Termia K1.")])`.
   - `index_folder` sobre una carpeta con un `a.txt` cualquiera.
   - El embedder recibe `["Manual del Termia K1.\n\nLlena el depósito."]`.

Además, **todos** los tests actuales siguen pasando sin tocar ninguno.

## Aceptación
- [ ] `uv run pytest -q tests/test_index_text.py` → 8 passed
- [ ] `uv run pytest -q` pasa entero (647 + 8 = 655)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `git diff tests/` → vacío (aparte del test nuevo)
- [ ] `grep -n "c.text for c in" src/docuchat/index/indexer.py src/docuchat/retrieval/searcher.py` → sin resultados

## Fuera de alcance
Generar contextos (111 y 112). Mostrar el contexto en la API o la web. No cambies `chunk_document`.
