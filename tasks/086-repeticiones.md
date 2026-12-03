# 086 · Repeticiones de la generación
Fase: 8 · Depende de: 085

## Objetivo
Repetir la evaluación de la generación N veces (`--runs N`) e informar de la media, el mínimo y el máximo de cada métrica, más la lista de **preguntas inestables**: las que cambian de resultado entre pasadas. Es la lección de q17 convertida en métrica: con una sola pasada no se ve la variabilidad. Con `--runs 1`, que es la opción por defecto, el informe no cambia.

## Archivos
- crear: `src/docuchat/evaluation/repeats.py`
- modificar: `src/docuchat/evaluation/report.py` (`render_runs_table` nuevo y su uso en `render_results`)
- modificar: `src/docuchat/evaluation/run.py` (`run_variant` y `main`)
- crear: `tests/evaluation/test_repeats.py`

## Interfaz
`src/docuchat/evaluation/repeats.py`, con docstring de módulo `"""Agregado de varias pasadas de la evaluación de generación."""`:
```python
from collections.abc import Sequence
from dataclasses import dataclass, field

from docuchat.evaluation.runner import GenerationReport, QuestionResult


@dataclass(frozen=True)
class Stat:
    """Media, mínimo y máximo de una métrica entre pasadas (None si ninguna pasada la tiene)."""

    mean: float | None
    low: float | None
    high: float | None


@dataclass(frozen=True)
class RunsSummary:
    """Resumen de N pasadas de generación."""

    runs: int
    keyword_accuracy: Stat
    citation_precision: Stat
    refusal_accuracy: Stat
    false_refusals: Stat
    faithfulness: Stat
    avg_total_s: Stat
    unstable: list[str] = field(default_factory=list)


def stat(values: Sequence[float | None]) -> Stat:
    """Stat de los valores que no son None."""


def outcome(result: QuestionResult) -> tuple[bool | None, bool]:
    """Resultado comparable de una pregunta: (keywords_ok, no_answer)."""


def unstable_questions(reports: Sequence[GenerationReport]) -> list[str]:
    """Ids cuyo resultado cambia entre pasadas, en el orden de la primera pasada."""


def summarize_runs(reports: Sequence[GenerationReport]) -> RunsSummary:
    """Resume varias pasadas de la misma variante."""
```

`report.py`:
```python
def render_runs_table(summary: RunsSummary) -> str:
    """Tabla Markdown de media, mínimo y máximo, más la línea de pasadas e inestables."""
```

`run.py`: `run_variant` gana `runs: int = 1` (después de `generation_chunk_size`).

## Comportamiento
1. `stat(values)`: descarta los `None`. Si no queda ninguno → `Stat(None, None, None)`. Si quedan → `Stat(sum / n, min, max)`.
2. `outcome(r)` → `(r.keywords_ok, r.no_answer)`.
3. `unstable_questions(reports)`:
   - Con 0 o 1 informes → `[]`.
   - Si no, para cada `id` de `reports[0].results`, en su orden, mira el `outcome` en cada pasada, buscando por id.
   - Es inestable si los resultados no son todos iguales, o si falta en alguna pasada.
   - Solo cuenta lo que mide `outcome`. Un cambio en el veredicto del juez no hace inestable una pregunta.
4. `summarize_runs(reports)`:
   - Vacío → `ValueError("sin pasadas")`.
   - `runs=len(reports)`.
   - Cada `Stat` sale de `stat([...])` sobre el campo homónimo de cada informe: `keyword_accuracy`, `citation_precision`, `refusal_accuracy`, `faithfulness` y `avg_total_s`. `false_refusals` se calcula con `float(r.false_refusals)`.
   - `unstable=unstable_questions(reports)`.
5. `render_runs_table(summary)`, líneas unidas con `"\n"` y sin salto final:
   ```
   | Métrica | Media | Mín | Máx |
   | --- | ---: | ---: | ---: |
   | Palabras clave correctas | {fmt(mean)} | {fmt(low)} | {fmt(high)} |
   | Precisión de citas | ... (fmt) |
   | Rechazo correcto | ... (fmt) |
   | Falsos rechazos | {fmt(mean, 2)} | {fmt(low, 0)} | {fmt(high, 0)} |
   | Fidelidad (juez) | ... (fmt) |        ← solo si summary.faithfulness.mean is not None
   | Tiempo total (media) | {fmt_seconds(mean)} | {fmt_seconds(low)} | {fmt_seconds(high)} |

   Pasadas: {runs} · Preguntas inestables: {", ".join(unstable) o "—"}
   ```
   Entre la tabla y la línea "Pasadas" hay una línea en blanco. `fmt` y `fmt_seconds` son las de `report.py`.
6. `render_results`, sección de generación, ampliando las reglas de la spec 084:
   - Caso (b), solo `base`: si `generations["base"]` tiene más de 1 informe, se escribe `f"Búsqueda híbrida, chunk {generation_chunk_size}."`, una línea en blanco y `render_runs_table(summarize_runs(runs))`, en lugar de la tabla de una pasada. Con 1 informe, igual que ahora.
   - Caso (c), varias variantes: para cada variante, `render_generation_table(runs[0])` si tiene 1 informe y `render_runs_table(summarize_runs(runs))` si tiene más.
   - La columna "Palabras clave" de la tabla por categoría solo aparece si hay **una** variante con **una** pasada. Si no, `render_category_table` recibe `generation=None`.
7. `run_variant(..., runs=1)`:
   - `runs < 1` → `ValueError("runs debe ser al menos 1")`, antes de indexar nada.
   - Con generación, construye el `Answerer` una sola vez y llama `runs` veces a `evaluate_generation`, pasando `judge`. Cada informe lleva `variant`.
   - `generations` tiene longitud `runs`.
   - Mensaje de progreso: `f"[{variant}] Evaluando generación (pasada {i}/{runs})..."`.
8. `main`:
   - Nueva opción `--runs` (`type=int`, por defecto 1, ayuda `"Pasadas de la generación, para medir la variabilidad"`).
   - Si `args.runs < 1` → `parser.error("--runs debe ser al menos 1")`.
   - Se pasa a cada `run_variant`.
   - El JSON no cambia de forma: `generations[v]` ya es una lista y ahora tiene `runs` elementos.

## Tests obligatorios
`tests/evaluation/test_repeats.py`. NO cambies los valores esperados. Usa `pytest.approx(..., abs=1e-6)` para las medias.

Helpers, en este archivo:
```python
def res(qid: str, kw: bool | None, no: bool) -> QuestionResult:
    return QuestionResult(id=qid, answerable=kw is not None, answer="x", no_answer=no,
                          keywords_ok=kw, citations_correct=0, citations_total=0,
                          first_token_s=None, total_s=1.0)


def gen(kw: float | None, fr: int, total: float, results: list[QuestionResult],
        faithfulness: float | None = None) -> GenerationReport:
    return GenerationReport(questions=len(results), answerable=0, unanswerable=0,
                            keyword_accuracy=kw, citation_precision=1.0, refusal_accuracy=1.0,
                            false_refusals=fr, avg_first_token_s=None, avg_total_s=total,
                            results=results, faithfulness=faithfulness)
```
`SameChat`, `FakeEmbedder` y el fixture de entorno limpio, como en las specs 084 y 085 (cópialos a este archivo).

1. `test_stat`:
   - `stat([0.5, None, 1.0]) == Stat(0.75, 0.5, 1.0)`;
   - `stat([]) == Stat(None, None, None)`;
   - `stat([None]) == Stat(None, None, None)`.
2. `test_unstable`: comparando
   - `r1 = gen(1.0, 0, 1.0, [res("a01", True, False), res("u01", None, True), res("a02", False, False)])`
   - `r2 = gen(1.0, 0, 1.0, [res("a01", True, False), res("u01", None, False), res("a02", True, False)])`

   `unstable_questions([r1, r2]) == ["u01", "a02"]`.
3. `test_unstable_falta_en_una_pasada`: `r1` con `a01` y `a02`, `r2` solo con `a01` (mismo resultado) → `["a02"]`.
4. `test_unstable_una_pasada`: `unstable_questions([r1]) == []`.
5. `test_summarize`: tres informes con `kw` = 0.9, 1.0 y 0.8, `fr` = 0, 1 y 2, `total` = 0.7, 0.8 y 0.75, e iguales `results=[res("a01", True, False)]`. Resultado:
   - `runs == 3`;
   - `keyword_accuracy == Stat(approx(0.9), 0.8, 1.0)`;
   - `false_refusals == Stat(1.0, 0.0, 2.0)`;
   - `faithfulness == Stat(None, None, None)`;
   - `avg_total_s.mean == approx(0.75)`;
   - `unstable == []`.
6. `test_summarize_vacio`: `summarize_runs([])` → `ValueError("sin pasadas")`.
7. `test_render_runs_table`: con `RunsSummary(runs=3, keyword_accuracy=Stat(0.9, 0.8, 1.0), citation_precision=Stat(0.95, 0.9, 1.0), refusal_accuracy=Stat(1.0, 1.0, 1.0), false_refusals=Stat(2 / 3, 0.0, 1.0), faithfulness=Stat(None, None, None), avg_total_s=Stat(0.75, 0.7, 0.8), unstable=["q17", "d07"])`, `render_runs_table(...).split("\n")` es exactamente:
   ```
   | Métrica | Media | Mín | Máx |
   | --- | ---: | ---: | ---: |
   | Palabras clave correctas | 0.900 | 0.800 | 1.000 |
   | Precisión de citas | 0.950 | 0.900 | 1.000 |
   | Rechazo correcto | 1.000 | 1.000 | 1.000 |
   | Falsos rechazos | 0.67 | 0 | 1 |
   | Tiempo total (media) | 0.75 s | 0.70 s | 0.80 s |

   Pasadas: 3 · Preguntas inestables: q17, d07
   ```
8. `test_render_runs_table_con_juez`: el mismo resumen con `faithfulness=Stat(0.9, 0.85, 0.95)` y `unstable=[]`:
   - la línea 6 es `"| Fidelidad (juez) | 0.900 | 0.850 | 0.950 |"`;
   - la línea 7 es la de tiempo total;
   - la última línea es `"Pasadas: 3 · Preguntas inestables: —"`.
9. `test_render_results_varias_pasadas`: `render_results(date="d", llm_model="m", embedding_model="e", generation_chunk_size=800, retrieval=[], generation=None, generations={"base": [g1, g2]})`, con dos `gen(...)` cualesquiera:
   - contiene `"| Métrica | Media | Mín | Máx |"` y `"Pasadas: 2"`;
   - no contiene `"| Métrica | Valor |"`.
10. `test_render_results_variantes_y_pasadas`: con `generations={"base": [g1, g2], "top3": [g1]}`, `"| Métrica | Media | Mín | Máx |"` aparece 1 vez y `"| Métrica | Valor |"` 1 vez.
11. `test_run_variant_tres_pasadas`: `run_variant(base, preguntas_v1, variant="base", chunk_sizes=[800], modes=[SearchMode.BM25], data_root=tmp_path / "ev", generation_chunk_size=800, runs=3, embedder=FakeEmbedder(), chat=SameChat("Respuesta [1]."))` sobre `samples/`:
    - `len(result.generations) == 3`;
    - todas con `questions == 42` y `variant == "base"`.
12. `test_run_variant_runs_cero`: `run_variant(..., runs=0, ...)` → `ValueError("runs debe ser al menos 1")`.
13. `test_main_runs_cero`: `main([... "--runs", "0", ...])` → `SystemExit` con `code == 2`.
14. `test_main_dos_pasadas`: con los parches de `test_main_con_juez` de la spec 085, pero sin `--judge`, `main` con `--runs 2 --chunk-sizes 800 --modes bm25` sobre `samples/` devuelve 0, y:
    - `r.md` contiene `"Pasadas: 2 · Preguntas inestables: —"`, porque `SameChat` siempre responde igual;
    - en el JSON, `len(generations["base"]) == 2`.

Total: **14 tests**.

Además, **todos** los tests actuales siguen pasando sin tocarlos.

## Aceptación
- [ ] `uv run pytest -q tests/evaluation/test_repeats.py` → 14 passed
- [ ] `uv run pytest -q` pasa entero (561 + 14 = 575)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `uv run python eval/run_eval.py --help` muestra `--runs`
- [ ] `git diff --stat tests/ eval/` solo muestra el archivo de test nuevo
- [ ] `wc -l src/docuchat/evaluation/*.py` → todos por debajo de 300

## Fuera de alcance
No repitas la recuperación: es determinista. No cambies `runner.py`. No regeneres `eval/results.md`. La puerta H1 (ejecutar la evaluación con oMLX) la hace el humano.
