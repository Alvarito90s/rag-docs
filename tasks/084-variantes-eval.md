# 084 · Variantes de evaluación
Fase: 8 · Depende de: 083

## Objetivo
Poder evaluar en una sola ejecución varias configuraciones ("variantes") y compararlas. Cada variante es un nombre y un conjunto de cambios sobre `Settings`; las fases 9 y 11 añadirán `rerank` y `contextual`. Con la variante `base` sola, que es la opción por defecto, el informe sale **idéntico al de ahora**.

## Archivos
- crear: `src/docuchat/evaluation/variants.py`
- modificar: `src/docuchat/evaluation/runner.py` (solo añadir el campo `variant` a `RetrievalReport` y a `GenerationReport`)
- modificar: `src/docuchat/evaluation/report.py` (`render_retrieval_table`, `render_category_table` y `render_results`)
- modificar: `src/docuchat/evaluation/run.py` (`run_variant` nuevo, `run_evaluation` como envoltura y `main`)
- crear: `tests/evaluation/test_variants.py`

Son 4 archivos de `src/`, pero en `runner.py` solo cambian 2 líneas.

## Interfaz
`src/docuchat/evaluation/variants.py`, con docstring de módulo `"""Variantes de evaluación: nombre → cambios sobre Settings."""`:
```python
from docuchat.config import Settings

VARIANTS: dict[str, dict[str, object]] = {"base": {}}


def parse_variants(text: str) -> list[str]:
    """'base, rerank' → ['base', 'rerank']; ValueError si vacía, repetida o desconocida."""


def variant_settings(base: Settings, name: str) -> Settings:
    """Copia de base con los cambios de la variante; ValueError si la variante o un ajuste no existen."""
```

`runner.py`, último campo de cada dataclass (después de los de la spec 083):
```python
    variant: str = "base"
```

`run.py`:
```python
@dataclass(frozen=True)
class VariantResult:
    """Informes de una variante: recuperación y una generación por pasada."""

    variant: str
    retrieval: list[RetrievalReport]
    generations: list[GenerationReport]  # vacía si no se evalúa la generación


def run_variant(
    base: Settings,
    questions: list[EvalQuestion],
    *,
    variant: str,
    chunk_sizes: list[int],
    modes: list[SearchMode],
    data_root: Path,
    generation_chunk_size: int | None,
    embedder: Embedder | None = None,
    chat: ChatModel | None = None,
) -> VariantResult:
    """Indexa, evalúa la recuperación y, si procede, la generación con los ajustes de una variante."""


def run_evaluation(...) -> tuple[list[RetrievalReport], GenerationReport | None]:
    """MISMA firma que ahora; envoltura de run_variant con variant="base"."""
```

`report.py`: nuevos parámetros de `render_results`, al final y con valor por defecto:
```python
    generations: Mapping[str, Sequence[GenerationReport]] | None = None,
    questions_file: str = "eval/questions.jsonl",
```

## Comportamiento
1. `parse_variants(text)`:
   - Separa por comas, quita espacios y descarta los nombres vacíos.
   - Sin nombres → `ValueError("indica al menos una variante")`.
   - Nombre repetido → `ValueError(f"variante repetida: {name}")`.
   - Nombre que no está en `VARIANTS` → `ValueError(f"variante desconocida: {name} (disponibles: {', '.join(VARIANTS)})")`.
   - Conserva el orden.
2. `variant_settings(base, name)`:
   - Nombre desconocido → el mismo `ValueError` de "variante desconocida".
   - Cada clave del diccionario de la variante tiene que estar en `Settings.model_fields`. Si no → `ValueError(f"ajuste desconocido en la variante {name}: {clave}")`.
   - Devuelve `base.model_copy(update=dict(VARIANTS[name]))`. `base` no se modifica.
3. `run_variant`:
   - Hace lo mismo que hoy hace `run_evaluation`, pero partiendo de `settings = variant_settings(base, variant)`.
   - La carpeta de datos es `data_root / variant`: llama a `eval_settings(settings, data_root / variant, cs)`.
   - Marca cada informe con su variante usando `dataclasses.replace(report, variant=variant)`, tanto los de recuperación como el de generación.
   - `generations` es `[informe]` si `generation_chunk_size` no es `None`, y `[]` si lo es.
   - Los `print` de progreso empiezan por `f"[{variant}] "`.
4. `run_evaluation`: misma firma y mismo resultado que ahora. Llama a `run_variant(..., variant="base", ...)` y devuelve `(result.retrieval, result.generations[0] if result.generations else None)`. Los tests 5 y 6 de `test_report_run.py` no se tocan y tienen que seguir pasando.
5. `main`:
   - Nueva opción `--variants`, con valor por defecto `"base"` y ayuda `"Variantes separadas por coma (ver evaluation/variants.py)"`.
   - Se valida con `parse_variants` justo después de `parse_args`. Si hay `ValueError` → `parser.error(str(e))`, que sale con código 2.
   - Dentro del `try` que ya captura `(OpenAIError, EmbeddingError)`, ejecuta `run_variant` para cada variante, en orden.
   - `retrieval` es la concatenación de los informes de todas las variantes, en orden.
   - `generations` es el diccionario `{variante: result.generations}`, solo con las variantes cuya lista no está vacía.
   - Llama a `render_results(..., retrieval=retrieval, generation=None, generations=generations or None, questions_file=args.questions)`.
   - El JSON queda así:
     ```python
     {"date": ..., "llm_model": ..., "embedding_model": ..., "variants": names,
      "retrieval": [asdict(r) ...],
      "generation": asdict(primera generación de la primera variante que tenga) o None,
      "generations": {v: [asdict(g) for g in gens] for v, gens in generations.items()}}
     ```
     La clave `"generation"` se mantiene por compatibilidad.
6. `render_retrieval_table`:
   - Si algún informe tiene `variant != "base"`, la tabla gana una primera columna:
     - cabecera `| Variante | Chunk | Modo | Chunks | Hit@1 | Hit@5 | MRR@10 | Fallos (top 5) |`;
     - separador `| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |`;
     - cada fila empieza por `| {r.variant} `.
   - Si no, sale exactamente igual que ahora.
7. `render_category_table`: si alguno de los informes filtrados por tamaño de chunk tiene `variant != "base"`, la etiqueta de columna es `Hit@1 {r.variant}/{r.mode}`. Si no, sigue siendo `Hit@1 {r.mode}`.
8. `render_results`:
   - La línea de introducción de la recuperación pasa a ser ``f"Preguntas con respuesta de `{questions_file}`; MRR sobre los 10 primeros resultados."``. Con el valor por defecto, el texto es igual que ahora.
   - Sección de generación:
     - a. `generations is None` → igual que ahora, con `generation`.
     - b. `list(generations) == ["base"]` → igual que (a) con `generation = generations["base"][0]`.
     - c. Cualquier otro caso → `f"Búsqueda híbrida, chunk {generation_chunk_size}."` y, por cada variante en orden: línea en blanco, `` f"### Variante `{v}`" ``, línea en blanco y `render_generation_table(runs[0])`.
   - La tabla por categoría (083) recibe como `generation` la única generación en los casos (a) y (b), y `None` en el (c).

## Tests obligatorios
`tests/evaluation/test_variants.py`. NO cambies los valores esperados. Reutiliza en este archivo el patrón de `tests/evaluation/test_report_run.py`: `FakeEmbedder`, un fixture que borre las variables `DOCUCHAT_*` con `monkeypatch.delenv` y haga `monkeypatch.chdir(tmp_path)`, y los `mock.patch` de `make_embedder` en `docuchat.index.indexer` y `docuchat.retrieval.searcher` para `main`. Para tener una segunda variante, usa `monkeypatch.setitem(variants.VARIANTS, "top3", {"top_k": 3})` (`import docuchat.evaluation.variants as variants`).

1. `test_variants_por_defecto`: `VARIANTS == {"base": {}}`.
2. `test_parse_variants`: `parse_variants("base") == ["base"]`; `parse_variants(" base , ") == ["base"]`; con `top3` añadida, `parse_variants("top3,base") == ["top3", "base"]`.
3. `test_parse_variants_errores` (parametrizado):
   - `""` → mensaje `"indica al menos una variante"`;
   - `"base,base"` → `"variante repetida: base"`;
   - `"base,nope"` → el mensaje empieza por `"variante desconocida: nope"`.
4. `test_variant_settings`: con `top3` añadida, `variant_settings(base, "top3").top_k == 3` y `base.top_k == 5`. Además, `variant_settings(base, "base").model_dump() == base.model_dump()`.
5. `test_variant_settings_errores`:
   - `variant_settings(base, "nope")` → `ValueError`;
   - con `monkeypatch.setitem(variants.VARIANTS, "mala", {"no_existe": 1})`, `variant_settings(base, "mala")` → `ValueError("ajuste desconocido en la variante mala: no_existe")`.
6. `test_run_variant` (indexa `samples/`, modo BM25, chunk 800, sin generación): con `top3` añadida, `run_variant(base, preguntas_v1, variant="top3", chunk_sizes=[800], modes=[SearchMode.BM25], data_root=tmp_path / "ev", generation_chunk_size=None, embedder=FakeEmbedder())`:
   - `result.variant == "top3"`;
   - `[r.variant for r in result.retrieval] == ["top3"]`;
   - `result.retrieval[0].hit_at_1 == approx(27 / 32)`;
   - `result.generations == []`;
   - `(tmp_path / "ev" / "top3" / "cs800").is_dir()`.
7. `test_run_evaluation_compatible`: `run_evaluation` con los mismos argumentos que el test 5 de `test_report_run.py` → `reports[0].variant == "base"` y `generation is None`.
8. `test_render_retrieval_table_con_variantes`: dos `RetrievalReport` de chunk 800 en modo bm25 (`chunks=26, questions=32, hit_at_1=0.84375, hit_at_5=1.0, mrr=0.9088541666666666, misses=[]`), uno con `variant="base"` y otro con `variant="top3"`. Las 4 líneas son exactamente:
   ```
   | Variante | Chunk | Modo | Chunks | Hit@1 | Hit@5 | MRR@10 | Fallos (top 5) |
   | --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
   | base | 800 | bm25 | 26 | 0.844 | 1.000 | 0.909 | — |
   | top3 | 800 | bm25 | 26 | 0.844 | 1.000 | 0.909 | — |
   ```
9. `test_render_results_una_generacion_igual`: con un `GenerationReport` `g` cualquiera, `render_results(..., generation=None, generations={"base": [g]})` es **idéntico**, byte a byte, a `render_results(..., generation=g)`, con el resto de argumentos iguales.
10. `test_render_results_varias_variantes`: `generations={"base": [g], "top3": [replace(g, variant="top3")]}` → el texto contiene `` "### Variante `base`" `` y `` "### Variante `top3`" ``, y `"| Métrica | Valor |"` aparece 2 veces.
11. `test_render_results_questions_file`: con `questions_file="eval/questions_v2.jsonl"`, el texto contiene ``"Preguntas con respuesta de `eval/questions_v2.jsonl`"``.
12. `test_category_labels_con_variantes`: un informe de chunk 800 con `variant="top3"`, `mode="bm25"` y `by_category={"literal": CategoryScores(10, 0.9, 1.0, 0.95)}` → la cabecera de `render_category_table([...], None, 800)` es `| Categoría | Preguntas | Hit@1 top3/bm25 |`.
13. `test_main_dos_variantes`: con `top3` añadida, `main` con los argumentos del test 7 de `test_report_run.py` más `--variants base,top3` devuelve 0, y:
    - `r.md` contiene `"| base | 800 | bm25 | 26 | 0.844 | 1.000 | 0.909 | — |"` y `"| top3 | 800 | bm25 | 26 | 0.844 | 1.000 | 0.909 | — |"`;
    - el JSON tiene `"variants" == ["base", "top3"]`, `"generations" == {}` y `"generation" is None`.
14. `test_main_variante_desconocida`: `main([... "--variants", "nope", ...])` → `pytest.raises(SystemExit)` con `code == 2`.

Además, **todos** los tests actuales siguen pasando sin tocarlos: `test_report_run.py`, `test_runner_*.py`, `test_categories.py` y `tests/test_readme.py`.

## Aceptación
- [ ] `uv run pytest -q tests/evaluation/test_variants.py` → 16 passed (14 tests; el 3 tiene 3 casos)
- [ ] `uv run pytest -q` pasa entero (522 + 16 = 538)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `uv run python eval/run_eval.py --help` muestra `--variants`
- [ ] `git diff --stat tests/ eval/` solo muestra el archivo de test nuevo
- [ ] `wc -l src/docuchat/evaluation/*.py` → todos por debajo de 300

## Fuera de alcance
No añadas variantes reales a `VARIANTS`: las añaden las fases 9 y 11. No implementes repeticiones (086) ni juez (085). No regeneres `eval/results.md`.
