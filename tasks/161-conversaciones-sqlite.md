# 161 · Conversaciones guardadas en SQLite
Fase: 16 · Depende de: 160

## Objetivo
Con la 160, el hilo vive solo en el navegador: al recargar la página se pierde. Con esta spec:
- el servidor guarda cada turno respondido en `data/conversations.sqlite3`;
- la web lista las conversaciones guardadas, las retoma y las borra;
- la URL `/?c=<id>` abre una conversación, así que recargar no la pierde.

Va detrás del mismo flag de la 160, **`conversation_enabled`**. Con el flag apagado no se crea el archivo, no se guarda nada y los endpoints nuevos devuelven 404.

## Archivos
- crear: `src/docuchat/generation/conversations.py` (`ConversationStore`)
- crear: `src/docuchat/api/routes_conversations.py` (router `/api/conversations`)
- modificar:
  - `src/docuchat/config.py` (`conversations_list_max` y la propiedad `conversations_path`);
  - `src/docuchat/api/app.py` (`Services.conversations` y registrar el router);
  - `src/docuchat/api/routes_api.py` (`AskRequest.conversation_id`, guardar el turno y `conversation_id` en `done`).
- copiar tal cual desde `tasks/assets/161/`: `templates/index.html`, `static/app.js` y `static/style.css`
- cambio autorizado: los tests de copias exactas que hoy comparan con `tasks/assets/160/` (`test_evidence.py`, `test_indexed.py`, `test_pinned_api.py` y `test_conversation_api.py`) pasan a comparar con `tasks/assets/161/`, porque las copias de 160 dejan de ser las vigentes
- crear: `tests/generation/test_conversations.py` y `tests/api/test_conversations_api.py`

## Interfaz
```python
# config.py
conversations_list_max: int = Field(default=50, gt=0)   # conversaciones que lista la API
@property
def conversations_path(self) -> Path: ...                # data_dir / "conversations.sqlite3"

# generation/conversations.py
TITLE_MAX_CHARS = 80

@dataclass(frozen=True)
class StoredTurn:
    question: str
    answer: str
    query: str

@dataclass(frozen=True)
class ConversationSummary:
    id: str
    title: str
    created_at: str      # ISO 8601 en UTC, con microsegundos
    updated_at: str
    turns: int

@dataclass(frozen=True)
class Conversation:
    id: str
    title: str
    created_at: str
    updated_at: str
    turns: list[StoredTurn]

def make_title(question: str) -> str: ...

class ConversationStore:
    def __init__(self, db_path: Path, clock: Callable[[], datetime] | None = None) -> None: ...
    def append(self, conversation_id: str | None, turn: StoredTurn) -> str: ...
    def get(self, conversation_id: str) -> Conversation | None: ...
    def list(self, limit: int) -> list[ConversationSummary]: ...
    def delete(self, conversation_id: str) -> bool: ...

# app.py
Services.conversations: ConversationStore | None

# routes_api.py
AskRequest.conversation_id: str | None = Field(default=None, max_length=64)
```

## Comportamiento
1. **Base de datos.** Dos tablas:
   - `conversations(id TEXT PRIMARY KEY, title, created_at, updated_at)`;
   - `turns(conversation_id, position, question, answer, query, created_at)`, con clave primaria `(conversation_id, position)`.

   Cada operación abre y cierra su propia conexión, porque FastAPI atiende las peticiones en varios hilos. `clock` sirve para fijar la hora en los tests; por defecto es `datetime.now(UTC)`.
2. **`make_title`**: une los espacios repetidos y quita los de los extremos. Si el texto pasa de `TITLE_MAX_CHARS`, lo corta a 79 caracteres sin espacio final y añade `…`.
3. **`append(id, turn)`**:
   - con `id=None` o un id que no existe, crea una conversación nueva con id `uuid4().hex` y título `make_title(turn.question)`;
   - añade el turno en la posición siguiente y actualiza `updated_at`;
   - devuelve el id.

   Un id que ya no existe (borrado en otra pestaña, por ejemplo) no es un error: empieza una conversación nueva.
4. **`get`**: devuelve los turnos por posición, o `None` si no existe.
5. **`list(limit)`**: ordena por `updated_at` de más reciente a más antigua y devuelve como mucho `limit`.
6. **`delete`**: borra la conversación y sus turnos. Devuelve `False` si no existía.
7. **`Services`**: si `settings.conversation_enabled`, crea `ConversationStore(settings.conversations_path)`; si no, `None`.
8. **`/api/ask`**:
   - si `services.conversations` existe y la respuesta no es "no lo sé", guarda `StoredTurn(body.question, answer.text, answer.query)` con `append(body.conversation_id, …)`;
   - el evento `done` añade `"conversation_id"`: el id devuelto, o `body.conversation_id` si no se guardó nada (`None` con el flag apagado);
   - el guardado va antes de emitir `done` y dentro del `try`: si falla, el stream termina con `error`.
9. **Router `/api/conversations`**. Todos los endpoints devuelven 404 "Conversaciones desactivadas" si `services.conversations` es `None`:
   - `GET /api/conversations` → `[{id, title, created_at, updated_at, turns}]`, con `limit=settings.conversations_list_max`;
   - `GET /api/conversations/{id}` → `{id, title, created_at, updated_at, turns: [{question, answer, query}]}`, o 404 "Conversación no encontrada";
   - `DELETE /api/conversations/{id}` → 204, o 404 si no existe.
10. **Web (asset 161)**, solo con `data-conversation="1"`:
    - bajo el formulario, `<details id="saved">` con «Conversaciones guardadas» y `<ul id="saved-list">`. Cada elemento lleva un botón con el título, la fecha y el número de turnos (lo rellena `app.js` desde `GET /api/conversations` al cargar y después de cada turno guardado), y un botón «Borrar» que pide confirmación;
    - al retomar una conversación, se carga con `GET /api/conversations/{id}`. Sus turnos pasan a ser el historial y se muestran en el hilo;
    - `app.js` envía `conversation_id` en cada pregunta y guarda el que devuelve `done`. La URL se actualiza a `/?c=<id>` con `history.replaceState`, y al abrir `/?c=<id>` se retoma esa conversación;
    - «Nueva conversación» vuelve a `/` y deja el id a `null`. Borrar la conversación abierta hace lo mismo;
    - el historial que se envía son los **últimos 20 turnos** (`AskRequest.history` admite como mucho 20). Sin este recorte, una conversación retomada de más de 20 turnos daría 422.

## Tests obligatorios
`tests/generation/test_conversations.py` (con un reloj falso que avanza un segundo por llamada):
1. `test_append_crea`: `append(None, t)` devuelve un id de 32 caracteres hexadecimales; `get` da el título `make_title(t.question)` y un turno igual a `t`.
2. `test_append_existente`: tres `append` al mismo id dan 3 turnos en orden, y `updated_at` es posterior a `created_at`.
3. `test_append_id_desconocido`: `append("no-existe", t)` crea una conversación con otro id.
4. `test_titulo`: `make_title("  a   b ")` es `"a b"`, y uno de 200 caracteres sale con 80, terminando en `…`.
5. `test_list_orden_y_limite`: tres conversaciones; añadir un turno a la primera la pone delante. Con `limit=2` salen 2, y `turns` cuenta bien.
6. `test_delete`: `True` la primera vez y `False` la segunda; `get` devuelve `None` y no quedan turnos en la tabla.
7. `test_persistencia`: otro `ConversationStore` sobre el mismo archivo ve los datos.

`tests/api/test_conversations_api.py` (cliente con `conversation_enabled=True`, chat falso que responde «Dato [1].» y documentos de `samples` indexados):
1. `test_ask_guarda`: la primera pregunta devuelve un `conversation_id` en `done`. Una segunda con ese id y su `history` devuelve el mismo id, y `GET /api/conversations/{id}` tiene 2 turnos.
2. `test_listado`: `GET /api/conversations` devuelve una entrada con `turns == 1` y las claves `id`, `title`, `created_at`, `updated_at` y `turns`.
3. `test_borrar`: `DELETE` da 204, y después `GET` da 404. `DELETE` de un id desconocido da 404.
4. `test_no_answer_no_guarda`: si el chat responde el texto de "no lo sé", `done.conversation_id` es `None` y la lista sigue vacía.
5. `test_flag_apagado`: con el flag apagado, `done.conversation_id` es `None`, `GET /api/conversations` da 404 y no existe `conversations.sqlite3`.
6. `test_index_saved`: con el flag, la página tiene `id="saved"` e `id="saved-list"`.
7. `test_copias_exactas_161`: `index.html`, `app.js` y `style.css` son copias exactas de `tasks/assets/161/`.
8. `test_conversations_path`: `settings.conversations_path == settings.data_dir / "conversations.sqlite3"` y `conversations_list_max == 50`.

## Aceptación
- [ ] `uv run pytest -q tests/generation/test_conversations.py tests/api/test_conversations_api.py` → 15 passed
- [ ] `uv run pytest -q` pasa entero (741 + 15 = 756)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores; todo `src/` por debajo de 300 líneas
- [ ] Navegador, con el flag y modelos falsos: preguntar dos veces, recargar y ver el hilo; retomar otra conversación desde la lista; borrarla; «Nueva conversación» vuelve a `/`

## Fuera de alcance
- Renombrar conversaciones, buscar en ellas o exportarlas (la exportación es la fase 22).
- Guardar las fuentes de cada turno: al retomar una conversación, el hilo muestra el texto sin citas, como en la 160.
- Una conversación desde la CLI.
