# 083 · Métricas de evaluación por categoría
Fase: 8 · Depende de: 082

## Objetivo
Desglosar la evaluación por la categoría de cada pregunta (spec 082): Hit@1, Hit@5 y MRR de la recuperación, y acierto de palabras clave de la generación. Se añade una tabla por categoría al informe. Con el dataset v1, en el que todo es `general`, el informe sale **exactamente igual que ahora**.

## Archivos
- crear: `src/docuchat/evaluation/categories.py`
- modificar: `src/docuchat/evaluation/runner.py` (solo `RetrievalReport`, `GenerationReport`, `evaluate_retrieval` y `evaluate_generation`, como se indica)
- modificar: `src/docuchat/evaluation/report.py` (añadir `render_category_table` y su llamada en `render_results`)
- crear: `tests/evaluation/test_categories.py`

## Interfaz
`src/docuchat/evaluation/categories.py`, con docstring de módulo `"""Métricas de evaluación agrupadas por categoría de pregunta."""`:
```python
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from docuchat.evaluation.dataset import EvalQuestion
from docuchat.evaluation.metrics import hit_at, mean_reciprocal_rank, ratio


@dataclass(frozen=True)
class CategoryScores:
    """Métricas de recuperación de una categoría."""

    questions: int
    hit_at_1: float
    hit_at_5: float
    mrr: float


def retrieval_by_category(
    questions: Sequence[EvalQuestion], ranks: Sequence[int | None]
) -> dict[str, CategoryScores]:
    """Agrupa por q.category los puestos alineados con questions."""


def keywords_by_category(
    questions: Sequence[EvalQuestion], keywords_ok: Mapping[str, bool | None]
) -> dict[str, float | None]:
    """Acierto de palabras clave por categoría, solo de las preguntas con respuesta."""
```
`categories.py` NO importa nada de `runner.py`; es al revés. Así se evita un import circular.

`runner.py`: añadir al final de cada dataclass, después de los campos actuales:
```python
# en RetrievalReport, después de misses:
    by_category: dict[str, CategoryScores] = field(default_factory=dict)

# en GenerationReport, después de results:
    keywords_by_category: dict[str, float | None] = field(default_factory=dict)
```

`report.py`:
```python
def render_category_table(
    retrieval: Sequence[RetrievalReport],
    generation: GenerationReport | None,
    chunk_size: int,
) -> str:
    """Tabla Markdown de Hit@1 por categoría (y palabras clave si hay generación); "" si no aplica."""
```

## Comportamiento
1. `retrieval_by_category`:
   - Si `len(questions) != len(ranks)` → `ValueError("questions y ranks deben tener la misma longitud")`.
   - Agrupa por `q.category`, con las claves en el orden en que aparecen por primera vez.
   - Para cada grupo devuelve `CategoryScores(questions=n, hit_at_1=hit_at(r, 1), hit_at_5=hit_at(r, 5), mrr=mean_reciprocal_rank(r))`, con las funciones que ya existen en `metrics.py`.
   - Entradas vacías → `{}`.
2. `keywords_by_category`:
   - Ignora las preguntas con `answerable=False`.
   - Agrupa el resto por categoría, en orden de primera aparición.
   - Valor de cada categoría: `ratio(aciertos, n)`, donde un acierto es `keywords_ok.get(q.id) is True`. Un id que falte en el mapa cuenta como fallo.
3. `evaluate_retrieval`: con los `ranks` que ya calcula (solo preguntas con respuesta), añade `by_category=retrieval_by_category(answerable_q, ranks)` al `RetrievalReport`. Nada más cambia.
4. `evaluate_generation`: añade `keywords_by_category=keywords_by_category(questions, {r.id: r.keywords_ok for r in results})` al `GenerationReport`. Nada más cambia.
5. `render_category_table(retrieval, generation, chunk_size)`:
   - Primero, `reports = [r for r in retrieval if r.chunk_size == chunk_size]`, en su orden.
   - Devuelve `""` si `reports` está vacío, o si `list(reports[0].by_category)` es `[]` o `["general"]`.
   - Las filas son las categorías de `reports[0].by_category`, en su orden.
   - Cabecera: `| Categoría | Preguntas | Hit@1 <modo> | ... |`, con una columna `Hit@1 {r.mode}` por informe. Si `generation is not None`, se añade la columna `Palabras clave` al final.
   - Separador: `| --- | ---: |` seguido de ` ---: |` por cada columna de métrica.
   - Fila: `| {cat} | {reports[0].by_category[cat].questions} |`, luego ` {fmt(r.by_category[cat].hit_at_1)} |` por informe (o ` — |` si la categoría no está en ese informe) y, si hay generación, ` {fmt(generation.keywords_by_category.get(cat))} |`.
   - Las líneas se unen con `"\n"`, sin salto final.
6. `render_results`: justo después de la tabla de recuperación (y de su línea en blanco), si `cs = generation_chunk_size if generation_chunk_size is not None else (retrieval[0].chunk_size if retrieval else None)` no es `None` y `render_category_table(retrieval, generation, cs)` no es `""`, inserta estas líneas antes de `## Generación`:
   ```
   ### Por categoría (chunk {cs})

   <tabla>

   ```
   Es decir: título, línea en blanco, tabla y línea en blanco. Si no aplica, el texto es idéntico al de ahora.
7. `run.py` no cambia: `asdict` ya serializa los campos nuevos en el JSON.

## Tests obligatorios
`tests/evaluation/test_categories.py`. NO cambies los valores esperados. Usa `pytest.approx(..., abs=1e-6)` para los floats calculados.

Helper:
```python
def q(qid: str, category: str, answerable: bool = True) -> EvalQuestion:
    if answerable:
        return EvalQuestion(id=qid, question="¿X?", expected_doc="a.pdf", expected_page=1,
                            answer_keywords=["x"], answerable=True, category=category)
    return EvalQuestion(id=qid, question="¿X?", answerable=False, category=category)
```

Para los tests que indexan, este fixture (no toques el de otros archivos):
```python
ROOT = Path(__file__).resolve().parents[2]

class FakeEmbedder:
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[float(len(t)), 1.0, 0.5] for t in texts]

@pytest.fixture()
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    for key in list(os.environ):
        if key.startswith("DOCUCHAT_"):
            monkeypatch.delenv(key)
    monkeypatch.chdir(tmp_path)
    return tmp_path

def bm25_report(tmp: Path, docs: str, questions_file: str) -> RetrievalReport:
    base = Settings(documents_dir=ROOT / docs)
    s = eval_settings(base, tmp / docs, 800)
    fake = FakeEmbedder()
    chunks = build_eval_index(s, fake)
    searcher = build_searcher(s, embedder=fake)
    qs = load_questions(ROOT / questions_file)
    return evaluate_retrieval(searcher, qs, SearchMode.BM25, chunk_size=800, chunks=chunks)
```

1. `test_retrieval_by_category`: `retrieval_by_category([q("a01", "x"), q("b01", "y"), q("a02", "x")], [1, None, 3])`. Las claves, en orden, son `["x", "y"]`. `x` → `questions=2, hit_at_1=0.5, hit_at_5=1.0, mrr≈0.666667`. `y` → `questions=1, hit_at_1=0.0, hit_at_5=0.0, mrr=0.0`.
2. `test_retrieval_by_category_longitud`: `retrieval_by_category([q("a01", "x")], [])` → `ValueError` con el mensaje `"questions y ranks deben tener la misma longitud"`.
3. `test_retrieval_by_category_vacio`: `retrieval_by_category([], []) == {}`.
4. `test_keywords_by_category`: preguntas `[q("a01", "x"), q("a02", "x"), q("b01", "y"), q("u01", "sin_respuesta", answerable=False)]`, mapa `{"a01": True, "a02": False, "u01": None}` (`b01` falta) → `{"x": 0.5, "y": 0.0}`. La clave `"sin_respuesta"` no aparece.
5. `test_bm25_v2_por_categoria(clean_env)`: `r = bm25_report(clean_env, "samples_v2", "eval/questions_v2.jsonl")`:
   - `r.chunks == 73`, `r.hit_at_1 == approx(0.7)`, `r.hit_at_5 == approx(0.8)`;
   - `list(r.by_category) == ["literal", "parafrasis", "numerica", "distractor", "implicita", "tabla", "profunda"]`;
   - `parafrasis` → `(10, 0.3, 0.4, 0.36)`;
   - `implicita` → `(10, 0.1, 0.4, 0.2503968)`;
   - `tabla` → `(10, 1.0, 1.0, 1.0)`;
   - `distractor` → `(10, 0.9, 0.9, 0.9111111)`.

   Cada tupla es `(questions, hit_at_1, hit_at_5, mrr)`.
6. `test_bm25_v1_general(clean_env)`: `r = bm25_report(clean_env, "samples", "eval/questions.jsonl")` → `list(r.by_category) == ["general"]` y `general` → `(32, 27/32, 1.0, 0.9088542)`.
7. `test_generation_por_categoria`: con `mk`, `CONTEXT`, `FakeRetriever` y `QueueChat` como en `tests/evaluation/test_runner_generation.py` (cópialos tal cual a este archivo; no los importes de otro test), un `Answerer(FakeRetriever(), chat, top_k=5, context_max_chars=6000)` y:
   - `A1 = EvalQuestion(id="a01", question="¿Alfa?", expected_doc="a.pdf", expected_page=1, answer_keywords=["alfa"], answerable=True, category="x")`;
   - `A2` igual, con `id="a02"`;
   - `U = EvalQuestion(id="u01", question="¿Y?", answerable=False, category="sin_respuesta")`;
   - `chat = QueueChat([["Es alfa [1]."], ["Ni idea [1]."], [NO_ANSWER]])`.

   `evaluate_generation(answerer, [A1, A2, U]).keywords_by_category == {"x": 0.5}`.
8. `test_render_category_table`: con
   - `r1 = RetrievalReport(chunk_size=800, mode="hybrid", chunks=73, questions=20, hit_at_1=0.5, hit_at_5=0.75, mrr=0.6, by_category={"literal": CategoryScores(10, 0.9, 1.0, 0.95), "implicita": CategoryScores(10, 0.1, 0.4, 0.25)})`;
   - `r2` = `chunk_size=800, mode="bm25"` con `by_category={"literal": CategoryScores(10, 0.8, 1.0, 0.9)}`, sin `implicita`;
   - `r3` = `chunk_size=500, mode="hybrid"` con `by_category={"literal": CategoryScores(10, 0.123, 1.0, 0.5)}`, que debe ignorarse;
   - `gen = GenerationReport(questions=20, answerable=20, unanswerable=0, keyword_accuracy=0.5, citation_precision=None, refusal_accuracy=None, false_refusals=0, avg_first_token_s=None, avg_total_s=0.0, keywords_by_category={"literal": 1.0, "implicita": 0.0})`.

   `render_category_table([r1, r2, r3], gen, 800).split("\n")` es exactamente:
   ```
   | Categoría | Preguntas | Hit@1 hybrid | Hit@1 bm25 | Palabras clave |
   | --- | ---: | ---: | ---: | ---: |
   | literal | 10 | 0.900 | 0.800 | 1.000 |
   | implicita | 10 | 0.100 | — | 0.000 |
   ```
9. `test_render_category_table_sin_generacion`: los mismos `r1` y `r2` con `generation=None` → la cabecera es `| Categoría | Preguntas | Hit@1 hybrid | Hit@1 bm25 |`, el separador `| --- | ---: | ---: | ---: |` y la primera fila `| literal | 10 | 0.900 | 0.800 |`.
10. `test_render_category_table_no_aplica`: devuelve `""` en dos casos:
    - solo con categoría `general`: un informe de chunk 800 con `by_category={"general": CategoryScores(32, 0.8, 1.0, 0.9)}`;
    - con `render_category_table([r1], None, 1200)`, porque no hay informes de ese tamaño.
11. `test_render_results_con_categorias`: `render_results(date="d", llm_model="m", embedding_model="e", generation_chunk_size=None, retrieval=[r1, r2], generation=None)`:
    - contiene `"### Por categoría (chunk 800)"`;
    - la tabla aparece antes de `"## Generación"`.
12. `test_render_results_v1_sin_cambios`: con un único informe cuyo `by_category` es `{"general": ...}`, el texto NO contiene `"Por categoría"`.
13. `test_defaults_compatibles`: `RetrievalReport(chunk_size=800, mode="bm25", chunks=1, questions=1, hit_at_1=1.0, hit_at_5=1.0, mrr=1.0).by_category == {}`. Y un `GenerationReport` construido sin `keywords_by_category` tiene `{}`.

Además, **todos** los tests actuales de `tests/evaluation/` y `tests/test_readme.py` siguen pasando sin tocarlos.

## Aceptación
- [ ] `uv run pytest -q tests/evaluation/test_categories.py` → 13 passed
- [ ] `uv run pytest -q` pasa entero (509 + 13 = 522; si 082-b ya está hecha, sigue siendo 522)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `git diff --stat tests/ eval/` solo muestra el archivo de test nuevo
- [ ] `wc -l src/docuchat/evaluation/*.py` → todos por debajo de 300

## Fuera de alcance
No toques `run.py`, `dataset.py`, `metrics.py` ni los tests existentes. No regeneres `eval/results.md`: los tests del README dependen de él. Las variantes y las repeticiones son las specs 084 y 086.
