# 162 · Evaluación de preguntas de seguimiento
Fase: 16 · Depende de: 160

## Objetivo
Medir si la reescritura de la 160 sirve de algo. Se añaden:
- 10 preguntas de categoría `seguimiento` sobre `samples_v2`, en un archivo propio: `eval/questions_seguimiento.jsonl`. Cada una llega con un turno anterior y no se entiende sin él ("¿Y cuál es su teléfono de soporte?", después de preguntar por el K3 Pro);
- historial en las preguntas de evaluación;
- las variantes `conversacion` y `sin_conversacion`.

Con esto, la puerta H11 decide si `conversation_enabled` se activa por defecto.

**Por qué en un archivo aparte y no dentro de `questions_v2.jsonl`:** los tests de las specs 082, 083 y 103 fijan el número de preguntas (80) y las métricas exactas del dataset v2. Añadir preguntas ahí obligaría a cambiar esos contratos. Con `--questions eval/questions_seguimiento.jsonl --documents-dir samples_v2` se mide igual.

## Archivos
- crear: `eval/questions_seguimiento.jsonl` (lo deja el cerebro; las respuestas del historial salen de las palabras clave verificadas del dataset v2)
- modificar: `src/docuchat/evaluation/dataset.py` (`EvalTurn` y `EvalQuestion.history`)
- modificar: `src/docuchat/evaluation/runner.py` (`turns_of`, el parámetro `rewrite` de `evaluate_retrieval` y el historial en `evaluate_generation`)
- crear: `src/docuchat/evaluation/conversation.py` (`make_rewriter`)
- modificar: `src/docuchat/evaluation/run.py` (solo `run_variant`: crea el rewriter y lo pasa)
- modificar: `src/docuchat/evaluation/variants.py` (dos entradas)
- crear: `tests/evaluation/test_seguimiento.py`

## Interfaz
```python
# dataset.py
class EvalTurn(BaseModel):            # frozen
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
EvalQuestion.history: list[EvalTurn] = Field(default_factory=list)

# runner.py
Rewrite = Callable[[str, Sequence[Turn]], str]       # (pregunta, historial) -> pregunta autónoma
def turns_of(q: EvalQuestion) -> list[Turn]: ...
def evaluate_retrieval(searcher, questions, mode, *, chunk_size, chunks,
                       rewrite: Rewrite | None = None) -> RetrievalReport: ...

# conversation.py
def make_rewriter(settings: Settings, questions: Sequence[EvalQuestion],
                  chat: ChatModel | None = None) -> Rewrite | None: ...

# variants.py
"conversacion": {"conversation_enabled": True},
"sin_conversacion": {"conversation_enabled": False},
```

## Comportamiento
1. `evaluate_retrieval`: si `rewrite` no es `None` y la pregunta tiene historial, busca `rewrite(q.question, turns_of(q))`. Si no, busca `q.question`, como ahora.
2. `evaluate_generation` llama a `answerer.ask(q.question, on_token=…, history=turns_of(q))`. El `Answerer` reescribe solo si tiene `Condenser`, es decir, si la variante activa `conversation_enabled`.
3. `make_rewriter`:
   - devuelve `None` si `settings.conversation_enabled` es `False` o ninguna pregunta tiene historial;
   - si no, crea un `Condenser(chat or make_chat_model(settings), max_turns=…, max_chars=…)` y devuelve una función con **memoria** por `(pregunta, historial)`. Así, la misma reescritura no se pide al LLM una vez por cada tamaño de chunk y cada modo.
4. `run_variant`: `rewrite = make_rewriter(settings, questions, chat)` una vez por variante, y se pasa a cada `evaluate_retrieval`.
5. Con las preguntas actuales, que no tienen historial, nada cambia: `rewrite` es `None` y `history=[]`.

## Tests obligatorios
`tests/evaluation/test_seguimiento.py`:
1. `test_dataset_seguimiento`: `load_questions("eval/questions_seguimiento.jsonl")` da 10 preguntas:
   - ids `s01` a `s10`, todas con respuesta y categoría `seguimiento`;
   - todas con 1 turno de historial;
   - `expected_doc` existe en `samples_v2/`.
2. `test_turno_valida`: un `EvalTurn` con `question=""` lanza `ValidationError`, y `EvalQuestion` sin `history` tiene `history == []`.
3. `test_v2_sin_historial`: las 80 preguntas de `eval/questions_v2.jsonl` tienen `history == []`.
4. `test_retrieval_reescribe`: con un searcher falso que guarda las consultas y un `rewrite` que devuelve `"R:" + pregunta`:
   - la pregunta con historial se busca como `"R:…"`;
   - la que no tiene historial se busca tal cual y `rewrite` no se llama para ella.
5. `test_retrieval_sin_rewrite`: con `rewrite=None`, se busca la pregunta original aunque tenga historial.
6. `test_generacion_pasa_historial`: un answerer falso que guarda los argumentos de `ask` recibe `history=[Turn(…)]` para la pregunta con historial y `[]` para la otra.
7. `test_make_rewriter`:
   - devuelve `None` con el flag apagado y también con el flag encendido si no hay historial;
   - con flag e historial, devuelve una función que limpia la respuesta del chat falso;
   - llamarla dos veces con lo mismo hace **una** sola llamada al chat.
8. `test_variantes`: `VARIANTS["conversacion"] == {"conversation_enabled": True}` y `VARIANTS["sin_conversacion"] == {"conversation_enabled": False}`.
9. `test_run_variant_conversacion` (embedder falso de los tests de `run`, chat falso y `generation_chunk_size=None`). `run_variant` con `variant="conversacion"`, 2 modos, 1 tamaño de chunk y 2 preguntas con historial:
   - el chat se llama exactamente 2 veces, una por pregunta gracias a la memoria;
   - el informe tiene 2 `RetrievalReport`.

## Aceptación
- [ ] `uv run pytest -q tests/evaluation/test_seguimiento.py` → 9 passed
- [ ] `uv run pytest -q` pasa entero (732 + 9 = 741)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores; `run.py` y `runner.py` por debajo de 300 líneas
- [ ] `uv run python eval/run_eval.py --questions eval/questions_seguimiento.jsonl --documents-dir samples_v2 --variants base,conversacion --skip-llm` funciona (necesita oMLX: es la puerta H11)

## Fuera de alcance
No se cambia `questions_v2.jsonl`. No se cambia el informe: la categoría `seguimiento` sale sola en la tabla por categoría. No se activa `conversation_enabled` por defecto (lo decide H11).
