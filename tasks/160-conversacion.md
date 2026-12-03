# 160 · Conversación: reescritura de la pregunta e historial
Fase: 16 · Depende de: 150

## Objetivo
Hoy cada pregunta empieza de cero. Si alguien pregunta "¿qué dice el contrato del precio?" y luego "¿y la adenda?", la segunda búsqueda no sabe de qué se habla. Con esta spec:
- `/api/ask` acepta el historial de la conversación;
- antes de buscar, el LLM reescribe la última pregunta como una pregunta autónoma ("¿y el K2?" → "¿Cada cuántos usos se limpia el filtro del Termia K2?");
- esa pregunta reescrita se usa para buscar y para responder;
- la web muestra el hilo y un botón "Nueva conversación".

Origen: punto 1 de `docs/PROPUESTA-v1.2.md` (el "Retrieval Query Generation" de Open WebUI).

Va detrás del flag **`conversation_enabled`, apagado por defecto** hasta medirlo en H11 (spec 162). Con el flag apagado, el historial se ignora y todo es idéntico a ahora.

Fuera de esta spec: guardar conversaciones en SQLite (161) y la categoría `seguimiento` de la evaluación (162).

## Archivos
- crear: `src/docuchat/generation/condense.py`
- modificar:
  - `src/docuchat/config.py` (3 campos);
  - `src/docuchat/generation/answer.py` (`Answer.query`, `Answerer(condenser)`, `standalone`, `finalize(query)`, `ask(history)` y `build_answerer`);
  - `src/docuchat/api/routes_api.py` (`TurnIn`, `AskRequest.history`, `ask` y `answer_to_dict`);
  - `src/docuchat/api/routes_web.py` (solo `index`: pasa `conversation_enabled`).
- copiar tal cual desde `tasks/assets/160/`: `templates/index.html`, `static/app.js` y `static/style.css`
- cambio autorizado: los tests de copias exactas de `index.html`, `app.js` y `style.css` (`test_evidence.py`, `test_indexed.py` y `test_pinned_api.py`) apuntan a `tasks/assets/160/`
- crear: `tests/generation/test_condense.py` y `tests/api/test_conversation_api.py`

## Interfaz
```python
# config.py, sección de generación
conversation_enabled: bool = False                     # reescribe la pregunta con el historial
conversation_max_turns: int = Field(default=4, gt=0)   # turnos anteriores que ve la reescritura
condense_max_chars: int = Field(default=400, gt=0)     # más largo → se descarta la reescritura

# generation/condense.py
CONDENSE_PROMPT: str
@dataclass(frozen=True)
class Turn:
    question: str
    answer: str
def build_condense_messages(history: Sequence[Turn], question: str, max_turns: int) -> list[Message]: ...
def clean_condensed(text: str, fallback: str, max_chars: int) -> str: ...
class Condenser:
    def __init__(self, chat: ChatModel, *, max_turns: int, max_chars: int) -> None: ...
    def condense(self, history: Sequence[Turn], question: str) -> str: ...

# answer.py
Answer.query: str = ""        # pregunta usada para buscar y responder (la reescrita, si la hay)
Answerer(..., condenser: Condenser | None = None)
def standalone(self, question: str, history: Sequence[Turn]) -> str: ...
def finalize(self, question, text, context, notes=(), query: str | None = None) -> Answer: ...
def ask(self, question, on_token=None, pinned=(), history: Sequence[Turn] = ()) -> Answer: ...
```

## Comportamiento
1. `build_condense_messages`:
   - un mensaje de sistema con `CONDENSE_PROMPT`: reescribir sin responder, sustituir las referencias por lo que significan, devolverla igual si ya se entiende sola y escribir solo la pregunta;
   - un mensaje de usuario `Conversación:\nUsuario: …\nAsistente: …\n…\n\nÚltima pregunta: {q}\n\nPregunta reescrita:`, con los últimos `max_turns` turnos y sin las marcas de cita `[n]`/`[1, 2]` en las respuestas.
2. `clean_condensed(text, fallback, max_chars)`:
   - toma la primera línea no vacía;
   - le quita un prefijo `Pregunta reescrita:` o `Pregunta:`, sin distinguir mayúsculas;
   - le quita las comillas `"`, `«»`, `“”` o `'` que la rodeen;
   - si queda vacía o pasa de `max_chars` → `fallback`.
3. `Condenser.condense`: sin historial devuelve `question` **sin llamar al LLM**. Con historial, une `chat.stream(...)` y aplica `clean_condensed(..., fallback=question)`.
4. `Answerer.standalone(question, history)`: si `condenser is None` o el historial está vacío → `question`. Si no, `condenser.condense(history, question)`. Los errores del LLM se propagan, y la API ya los convierte en el evento `error`.
5. `ask(question, …, history)`: `q = standalone(...)`, y luego `retrieve_pinned(q, pinned)`, `stream(q, ctx)` y `finalize(question, text, ctx, notes, query=q)`. `Answer.question` es la original y `Answer.query`, `q`. Si `query` es `None`, `finalize` usa `question`.
6. `build_answerer`: crea el `ChatModel` una vez y, si `settings.conversation_enabled`, `Condenser(chat, max_turns=conversation_max_turns, max_chars=condense_max_chars)`.
7. API:
   - `TurnIn(BaseModel)` con `question: str` y `answer: str`, y `AskRequest.history: list[TurnIn] = Field(default_factory=list, max_length=20)`;
   - en `/api/ask`, `q = answerer.standalone(...)` va **dentro** del `try`;
   - si `q != body.question`, se emite antes de los tokens `event: query`, `data: {"text": q}`;
   - `done` añade `"query": answer.query`.
8. Web (asset 160):
   - la plantilla pone `data-conversation="1"` o `"0"` en `#ask-form`, según el flag;
   - con `"1"`, `app.js` guarda los turnos (pregunta y texto de la respuesta) y los envía en `history`. También muestra los turnos anteriores en `<ol id="thread">`, sobre la respuesta actual, y la línea "Buscado como: …" cuando llega `query`. Un botón `#new-conversation` vacía el hilo;
   - con `"0"`, nada cambia: no se envía historial y el hilo queda oculto;
   - las respuestas con error o "no lo sé" no se guardan en el historial.

## Tests obligatorios
`tests/generation/test_condense.py`:
1. `test_mensajes`: con 6 turnos y `max_turns=4`, el mensaje de usuario contiene los turnos 3 a 6 y no el 1 ni el 2. No contiene `[1]` ni `[2, 3]`, y termina en `"Última pregunta: ¿y el K2?\n\nPregunta reescrita:"`.
2. `test_clean` (parametrizado):
   - `"Pregunta reescrita: «¿Qué precio tiene?»"` → `"¿Qué precio tiene?"`;
   - `"\n  \"¿Hola?\"\nexplicación"` → `"¿Hola?"`;
   - `""` → fallback;
   - una línea de 500 caracteres con `max_chars=400` → fallback.
3. `test_sin_historial_no_llama`: `Condenser(chat).condense([], "q") == "q"` y `chat.calls == []`.
4. `test_con_historial`: FakeChat `["«¿Cada cuántos usos se limpia ", "el filtro del Termia K2?»"]` → `"¿Cada cuántos usos se limpia el filtro del Termia K2?"`.
5. `test_answerer_reescribe`: con un chat que responde primero la reescritura `"P2"` y luego `"Dato [1]."`, y un retriever que guarda las consultas:
   - `ask("¿y el K2?", history=[Turn("¿Filtro K1?", "Cada 120 usos [1].")])` hace que el retriever reciba `"P2"`;
   - la segunda llamada al chat contiene `"Pregunta: P2"`;
   - `answer.question == "¿y el K2?"` y `answer.query == "P2"`.
6. `test_answerer_sin_condenser`: sin condenser, con historial → el retriever recibe la pregunta original, el chat se llama 1 vez y `answer.query` es la original.
7. `test_build_answerer_flag`:
   - con `Settings(conversation_enabled=False)` → `_condenser is None`;
   - con `True` → `isinstance(_condenser, Condenser)`;
   - pasa `chat` y `retriever` falsos.
8. `test_defaults` (fixture `settings`): `conversation_enabled is False`, `conversation_max_turns == 4` y `condense_max_chars == 400`.

`tests/api/test_conversation_api.py`, con una app propia: `create_app(api_settings.model_copy(update={"conversation_enabled": True}), embedder, chat=SeqChat([...]))`, ingestada.
9. `test_query_event`: con historial de 1 turno y un chat que responde `"Pregunta autónoma"` y luego `"Dato [1]."`, los eventos son `query {"text": "Pregunta autónoma"}`, uno o varios `token` y `done`, con `done.query == "Pregunta autónoma"`.
10. `test_flag_apagado_ignora_historial`: con la app normal de `conftest` (flag apagado) y `history` → no hay evento `query`, `len(chat.calls) == 1` y `done.query == "pregunta"`.
11. `test_historial_maximo`: 21 turnos → 422.
12. `test_index_data_conversation`: la app normal da `data-conversation="0"` y la del flag, `data-conversation="1"`. Las dos contienen `id="thread"` e `id="new-conversation"`.
13. `test_copias_exactas_160`: `index.html`, `app.js` y `style.css` son idénticos a los de `tasks/assets/160/`.

## Aceptación
- [ ] `uv run pytest -q tests/generation/test_condense.py tests/api/test_conversation_api.py` → 13 passed (el test 2 cuenta como 1 función con 4 casos: 16 ítems en total)
- [ ] `uv run pytest -q` pasa entero (716 + 16 = 732)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores; ningún archivo de `src/` llega a 300 líneas
- [ ] En el navegador, con el flag activado: dos preguntas seguidas muestran el hilo, "Buscado como: …" en la segunda y "Nueva conversación" vacía el hilo.

## Fuera de alcance
No se persiste nada en el servidor: el historial vive en la página. No cambia el prompt de respuesta. No se reescribe con historial en la CLI.
