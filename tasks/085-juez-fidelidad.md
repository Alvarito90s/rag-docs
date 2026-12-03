# 085 · Juez de fidelidad (opcional)
Fase: 8 · Depende de: 084

## Objetivo
Medir si lo que afirma cada respuesta está respaldado por los fragmentos que cita. El juez es un LLM que recibe la pregunta, la respuesta y los fragmentos citados, y devuelve un veredicto en JSON. Se activa con `--judge` y, sin esa opción, la evaluación no cambia.

## Archivos
- crear: `src/docuchat/evaluation/judge.py`
- modificar: `src/docuchat/evaluation/runner.py` (`QuestionResult`, `GenerationReport` y `evaluate_generation`)
- modificar: `src/docuchat/evaluation/report.py` (`render_generation_table` y `render_results`)
- modificar: `src/docuchat/evaluation/run.py` (`run_variant` y `main`)
- crear: `tests/evaluation/test_judge.py`

## Interfaz
`src/docuchat/evaluation/judge.py`, con docstring de módulo `"""Juez de fidelidad: ¿está respaldada la respuesta por los fragmentos que cita?"""`:
```python
import json
from collections.abc import Sequence
from dataclasses import dataclass, field

from docuchat.generation.answer import Answer
from docuchat.generation.llm_client import ChatModel
from docuchat.generation.prompts import Message

JUDGE_PROMPT = (
    "Eres un revisor estricto. Recibes una pregunta, una respuesta y los fragmentos de "
    "documentos que la respuesta cita. Comprueba si cada afirmación de la respuesta está "
    "respaldada por los fragmentos; ignora los números de cita entre corchetes. Responde "
    "SOLO con un objeto JSON, sin texto antes ni después, con esta forma: "
    '{"supported": true o false, "unsupported": [afirmaciones sin respaldo, copiadas de la respuesta]}. '
    'Si todo está respaldado, "unsupported" es una lista vacía.'
)
NO_CITATIONS = "la respuesta no cita ningún fragmento"


@dataclass(frozen=True)
class Verdict:
    """Veredicto del juez."""

    supported: bool
    unsupported: list[str] = field(default_factory=list)


def build_judge_messages(question: str, answer: str, passages: Sequence[str]) -> list[Message]:
    """Mensajes de sistema y usuario para el juez."""


def parse_verdict(text: str) -> Verdict | None:
    """Extrae el veredicto del texto del juez; None si no es un JSON válido con la forma esperada."""


def cited_passages(answer: Answer) -> list[str]:
    """Textos de los chunks citados por la respuesta, sin repetir, en orden de cita."""


class Judge:
    """Juez de fidelidad sobre cualquier ChatModel."""

    def __init__(self, chat: ChatModel) -> None: ...

    def judge(self, question: str, answer: str, passages: Sequence[str]) -> Verdict | None:
        """Veredicto del LLM; sin fragmentos, Verdict(False, [NO_CITATIONS]) sin llamar al LLM."""
```
`JUDGE_PROMPT` se copia tal cual: un test compara su texto. Si ruff (E501) se queja de la línea larga, pártela en dos literales que se concatenen, **sin cambiar el texto resultante**.

`runner.py`, campos nuevos al final de cada dataclass:
```python
# QuestionResult:
    faithful: bool | None = None  # None: no juzgada (rechazo, sin juez o veredicto ilegible)
    unsupported: list[str] = field(default_factory=list)

# GenerationReport:
    judged: int = 0  # respuestas con veredicto
    unjudged: int = 0  # respuestas juzgables cuyo veredicto no se pudo leer
    faithfulness: float | None = None  # respaldadas / judged
```
`evaluate_generation` gana un último parámetro: `judge: Judge | None = None`.

`run.py`: `run_variant` gana `judge: Judge | None = None` (último parámetro) y lo pasa a `evaluate_generation`. Importa `make_chat_model` así: `from docuchat.generation.llm_client import make_chat_model`. Los tests lo parchean en `docuchat.evaluation.run.make_chat_model`.

`report.py`: `render_results` gana un último parámetro, `judge_model: str | None = None`.

## Comportamiento
1. `build_judge_messages`:
   - Devuelve `[{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": user}]`.
   - `user = f"Pregunta: {question}\n\nRespuesta: {answer}\n\nFragmentos citados:\n" + "\n\n".join(f"[{i}] {p}" for i, p in enumerate(passages, start=1))`.
2. `parse_verdict(text)`:
   - a. `i = text.find("{")` y `j = text.rfind("}")`. Si alguno es `-1` o `j < i` → `None`.
   - b. `json.loads(text[i : j + 1])`. Si da `json.JSONDecodeError` → `None`.
   - c. Si el resultado no es un `dict`, o `"supported"` no es un `bool` (comprueba con `isinstance(x, bool)`) → `None`.
   - d. `"unsupported"`: si falta → `[]`. Si no es una lista de `str` → `None`.
   - e. Devuelve `Verdict(supported=data["supported"] and not unsupported, unsupported=unsupported)`. Si el juez dice `true` pero lista afirmaciones sin respaldo, manda la lista.
3. `cited_passages(answer)`: recorre `answer.sources` en orden. Por cada número que no haya salido antes y que cumpla `1 <= s.number <= len(answer.context)`, añade `answer.context[s.number - 1].chunk.text`.
4. `Judge.judge`:
   - Sin `passages` → `Verdict(False, [NO_CITATIONS])`, sin llamar al LLM.
   - Con fragmentos: `text = "".join(self._chat.stream(build_judge_messages(...)))` y devuelve `parse_verdict(text)`.
   - No captura excepciones del servidor: las de `openai` suben hasta `main`, que ya las gestiona.
5. `evaluate_generation(..., judge=None)`:
   - Sin juez, nada cambia: `judged=0`, `unjudged=0`, `faithfulness=None` y todos los `faithful` a `None`.
   - Con juez, para cada respuesta que **no** sea un rechazo (`no_answer` es False), también en preguntas sin respuesta, porque ahí una respuesta inventada es justo lo que hay que detectar: `verdict = judge.judge(q.question, answer.text, cited_passages(answer))`.
   - La llamada al juez va **después** de tomar `end = clock()`: los tiempos de respuesta no incluyen al juez.
   - `verdict is None` → `unjudged += 1` y `faithful=None`.
   - Si no → `judged += 1`, `faithful=verdict.supported` y `unsupported=verdict.unsupported`.
   - Al final, `faithfulness = ratio(respaldadas, judged)`.
6. `render_generation_table(report)`:
   - Si `report.judged + report.unjudged > 0`, inserta justo después de la fila `| Falsos rechazos | ... |` la fila `f"| Fidelidad (juez) | {fmt(report.faithfulness)} ({report.judged} juzgadas, {report.unjudged} sin juzgar) |"`.
   - Si alguna respuesta tiene `faithful is False`, añade al final, después de la sección "Fallos:" si existe: una línea en blanco, `"Sin respaldo según el juez:"` y una línea por respuesta, `f"- {r.id}: {texto}"`. `texto` es `"; ".join(r.unsupported)` con los espacios colapsados, recortado a 160 caracteres y con `"…"` si se recorta.
   - Sin juez, la tabla es idéntica a la de ahora.
7. `render_results(..., judge_model=None)`:
   - Si `judge_model` no es `None`, la línea de cabecera termina con `` f" · Juez: `{judge_model}`" ``.
   - Si además `judge_model == llm_model`, justo después de esa línea van una línea en blanco y `"Nota: el juez es el mismo modelo que responde; la fidelidad es orientativa."`.
   - Con `None`, el texto es idéntico al de ahora.
8. `main`:
   - Nuevas opciones: `--judge` (`store_true`, ayuda `"Juzga la fidelidad de cada respuesta con un LLM"`) y `--judge-model` (por defecto `None`, ayuda `"Modelo del juez (por defecto DOCUCHAT_LLM_MODEL)"`).
   - `--judge` junto con `--skip-llm` → `parser.error("--judge necesita la generación: quita --skip-llm")`.
   - Con `--judge`: `judge_model = args.judge_model or base.llm_model` y `judge = Judge(make_chat_model(base.model_copy(update={"llm_model": judge_model})))`. Se pasa a cada `run_variant`, y `render_results` recibe `judge_model=judge_model`. Sin `--judge`: `judge=None` y `judge_model=None`.

## Tests obligatorios
`tests/evaluation/test_judge.py`. NO cambies los valores esperados.

Fakes, en este archivo:
```python
class ScriptChat:
    """Cada stream devuelve la siguiente respuesta de la cola y guarda los mensajes."""

    def __init__(self, answers: list[str]) -> None:
        self.answers = list(answers)
        self.calls: list[list[Message]] = []

    def stream(self, messages: Sequence[Message]) -> Iterator[str]:
        self.calls.append(list(messages))
        yield self.answers.pop(0)


class SameChat:
    """Siempre la misma respuesta."""

    def __init__(self, text: str) -> None:
        self.text = text

    def stream(self, messages: Sequence[Message]) -> Iterator[str]:
        yield self.text
```
Copia además `mk`, `CONTEXT` y `FakeRetriever` de `tests/evaluation/test_runner_generation.py`.

1. `test_prompt_literal`: `JUDGE_PROMPT` empieza por `"Eres un revisor estricto."` y contiene `'"supported"'` y `'"unsupported"'`.
2. `test_parse_valido`: `parse_verdict('{"supported": true, "unsupported": []}') == Verdict(True, [])`.
3. `test_parse_con_texto_alrededor`: `parse_verdict('Aquí va:\n```json\n{"supported": false, "unsupported": ["X"]}\n```') == Verdict(False, ["X"])`.
4. `test_parse_incoherente`: `parse_verdict('{"supported": true, "unsupported": ["Y"]}') == Verdict(False, ["Y"])`.
5. `test_parse_sin_lista`: `parse_verdict('{"supported": true}') == Verdict(True, [])`.
6. `test_parse_invalido` (parametrizado, 6 casos, todos devuelven `None`): `"no es json"`, `'{"supported": "sí"}'`, `'{"supported": true, "unsupported": "x"}'`, `'{"supported": true, "unsupported": [1]}'`, `"{roto}"`, `"[]"`.
7. `test_build_judge_messages`: `build_judge_messages("¿P?", "R [1].", ["Uno.", "Dos."])` → 2 mensajes. El primero es `{"role": "system", "content": JUDGE_PROMPT}`. El contenido del segundo es exactamente `"Pregunta: ¿P?\n\nRespuesta: R [1].\n\nFragmentos citados:\n[1] Uno.\n\n[2] Dos."`.
8. `test_judge_llama_al_llm`: `chat = ScriptChat(['{"supported": true, "unsupported": []}'])` → `Judge(chat).judge("¿P?", "R", ["Uno."]) == Verdict(True, [])` y `len(chat.calls) == 1`.
9. `test_judge_sin_fragmentos`: `Judge(chat).judge("¿P?", "R", []) == Verdict(False, [NO_CITATIONS])` y `len(chat.calls) == 0`.
10. `test_cited_passages`: `Answer(question="q", text="t", sources=[Source(2, "b.md", 2), Source(1, "a.pdf", 1), Source(2, "b.md", 2)], invalid_citations=[], no_answer=False, context=CONTEXT)` → `cited_passages(...) == ["Beta.", "Alfa."]`.
11. `test_generacion_con_juez`:
    - `A = EvalQuestion(id="a01", question="¿Alfa?", expected_doc="a.pdf", expected_page=1, answer_keywords=["alfa"], answerable=True)`;
    - `A2` igual, con `id="a02"`;
    - `U = EvalQuestion(id="u01", question="¿Y?", answerable=False)`;
    - el `Answerer` usa `ScriptChat(["Es alfa [1].", NO_ANSWER, "Inventado [1]."])`;
    - el juez es `Judge(ScriptChat(['{"supported": true, "unsupported": []}', '{"supported": false, "unsupported": ["Inventado"]}']))`.

    `evaluate_generation(answerer, [A, U, A2], judge=juez)` da:
    - `judged == 2`, `unjudged == 0`, `faithfulness == 0.5`;
    - `[r.faithful for r in report.results] == [True, None, False]`;
    - `report.results[2].unsupported == ["Inventado"]`.
12. `test_generacion_juez_ilegible`: como el 11, pero solo con `[A]` y el juez respondiendo `"no sé"` → `judged == 0`, `unjudged == 1`, `faithfulness is None` y `results[0].faithful is None`.
13. `test_generacion_sin_juez`: `evaluate_generation(answerer, [A])` sin `judge` → `judged == 0`, `unjudged == 0`, `faithfulness is None` y `results[0].faithful is None`.
14. `test_tabla_con_fidelidad`: un `GenerationReport(questions=2, answerable=2, unanswerable=0, keyword_accuracy=1.0, citation_precision=1.0, refusal_accuracy=None, false_refusals=0, avg_first_token_s=0.5, avg_total_s=1.0, judged=2, unjudged=1, faithfulness=0.5, results=[QuestionResult(id="a02", answerable=True, answer="Inventado [1].", no_answer=False, keywords_ok=True, citations_correct=1, citations_total=1, first_token_s=0.5, total_s=1.0, faithful=False, unsupported=["Inventado"])])`. Comprueba:
    - `lines[6] == "| Falsos rechazos | 0 |"`;
    - `lines[7] == "| Fidelidad (juez) | 0.500 (2 juzgadas, 1 sin juzgar) |"`;
    - `lines[8] == "| Primer token (media) | 0.50 s |"`;
    - el texto contiene `"Sin respaldo según el juez:"` y `"- a02: Inventado"`.
15. `test_tabla_sin_juez`: el mismo informe con `judged=0, unjudged=0, faithfulness=None` y `faithful=None` → el texto no contiene `"Fidelidad"` ni `"Sin respaldo"`.
16. `test_render_results_juez`:
    - con `judge_model="m"` y `llm_model="m"`, el texto contiene `` "· Juez: `m`" `` y `"Nota: el juez es el mismo modelo que responde; la fidelidad es orientativa."`;
    - con `judge_model="otro"`, contiene `` "· Juez: `otro`" `` y no contiene `"Nota:"`;
    - con `judge_model=None`, no contiene `"Juez"`.
17. `test_main_judge_sin_llm`: `main([... "--skip-llm", "--judge", ...])` → `SystemExit` con `code == 2`.
18. `test_main_con_juez`: con el fixture de entorno limpio de la spec 084, más estos parches:
    - los dos `make_embedder` (en `docuchat.index.indexer` y `docuchat.retrieval.searcher`) con `FakeEmbedder`;
    - `"docuchat.generation.answer.make_chat_model"` devolviendo `SameChat("Respuesta [1].")`;
    - `"docuchat.evaluation.run.make_chat_model"` devolviendo `SameChat('{"supported": true, "unsupported": []}')`.

    `main` con `--judge --chunk-sizes 800 --modes bm25` sobre `samples/` y `eval/questions.jsonl` devuelve 0, y:
    - `r.md` contiene `"| Fidelidad (juez) | 1.000 (42 juzgadas, 0 sin juzgar) |"` y `"· Juez: `"`;
    - el JSON tiene `generation.judged == 42`.

Total: 18 funciones de test; el 6 tiene 6 casos, así que son 17 + 6 = **23 tests**.

Además, **todos** los tests actuales siguen pasando sin tocarlos.

## Aceptación
- [ ] `uv run pytest -q tests/evaluation/test_judge.py` → 23 passed
- [ ] `uv run pytest -q` pasa entero (538 + 23 = 561)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `uv run python eval/run_eval.py --help` muestra `--judge` y `--judge-model`
- [ ] `git diff --stat tests/ eval/` solo muestra el archivo de test nuevo
- [ ] `wc -l src/docuchat/evaluation/*.py` → todos por debajo de 300

## Fuera de alcance
No cambies el prompt de generación (`generation/prompts.py`) ni `Settings`: el modelo del juez entra por `--judge-model`. No implementes repeticiones (086). No regeneres `eval/results.md`.
