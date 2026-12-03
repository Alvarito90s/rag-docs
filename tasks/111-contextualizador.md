# 111 · Contextualizador con caché
Fase: 11 · Depende de: 110

## Objetivo
Un componente que, con el LLM local, genera el `context` de un chunk: una o dos frases que lo sitúan en su documento. Las respuestas se guardan en una caché SQLite, para que reindexar o repetir la evaluación no vuelva a llamar al LLM. El indexador lo usará en la 112; en esta spec no lo usa nadie.

**Cambio respecto al ROADMAP: la ventana no es solo la página.** El LLM recibe:
- el **principio del documento** (`contextual_head_chars`);
- la **página** del chunk (`contextual_window_chars`).

Con solo la página, el contexto no puede situar las páginas 2, 3 y 6 de los manuales de `samples_v2`, que no nombran el modelo. Esa es justo la trampa que mide esta fase.

El cerebro lo comprobó con un prototipo que usa exactamente este prompt y estos valores: 73 contextos en 64 s (0.87 s de media, sin razonamiento). Las páginas trampa quedan bien situadas, por ejemplo «Fragmento de la página 2 del manual del hervidor Termia K1, correspondiente a la sección de uso diario.».

## Archivos
- crear: `src/docuchat/index/contextualizer.py`
- modificar: `src/docuchat/config.py` (campos nuevos y la propiedad `context_cache_path`)
- crear: `tests/index/test_contextualizer.py`

## Interfaz
`config.py`, sección nueva después de los campos del reranker:
```python
    # Retrieval contextual (fase 11; apagado por defecto)
    contextual_enabled: bool = False
    contextual_model: str = ""  # vacío = llm_model
    contextual_head_chars: int = Field(default=1500, gt=0)  # principio del documento
    contextual_window_chars: int = Field(default=3000, gt=0)  # página del chunk
    contextual_max_chars: int = Field(default=300, gt=0)  # recorte del contexto generado
    contextual_max_tokens: int = Field(default=200, gt=0)
```
y, junto a `fts_path`:
```python
    @property
    def context_cache_path(self) -> Path:
        """Caché SQLite de contextos generados (reset_index no la borra)."""
        return self.data_dir / "context_cache.sqlite3"
```

`contextualizer.py`:
```python
CONTEXT_PROMPT_VERSION = "1"
CONTEXT_PROMPT = """<documento>
{head}
</documento>

<pagina numero="{page}">
{page_text}
</pagina>

Este fragmento pertenece a esa página del documento «{source}»:
<fragmento>
{chunk}
</fragmento>

Escribe una o dos frases breves que sitúen el fragmento dentro del documento: de qué documento trata y, si aparecen en el documento, el producto, la versión o la fecha y la sección. Sirven para encontrar el fragmento en una búsqueda. Responde solo con esas frases, en español, sin datos que no estén en el documento."""


def document_head(doc: Document, chars: int) -> str:
    """Los primeros chars caracteres de las páginas unidas con "\\n\\n"."""


def build_context_prompt(doc: Document, chunk: Chunk, *, head_chars: int, window_chars: int) -> str:
    """CONTEXT_PROMPT relleno con el principio del documento, la página (recortada) y el chunk."""


def cache_key(model: str, prompt: str) -> str:
    """sha256 hex de f"{CONTEXT_PROMPT_VERSION}\\n{model}\\n{prompt}"."""


class ContextCache:
    """Caché persistente clave → contexto en SQLite."""

    def __init__(self, path: Path) -> None: ...
    def get(self, key: str) -> str | None: ...
    def put(self, key: str, context: str) -> None: ...
    def count(self) -> int: ...


class Contextualizer:
    """Genera el contexto de un chunk con el LLM, usando la caché."""

    def __init__(
        self,
        chat: ChatModel,
        model: str,
        cache: ContextCache,
        *,
        head_chars: int,
        window_chars: int,
        max_chars: int,
    ) -> None: ...

    @property
    def llm_calls(self) -> int:
        """Llamadas al LLM hechas por esta instancia (las de la caché no cuentan)."""

    def context_for(self, doc: Document, chunk: Chunk) -> str:
        """Contexto del chunk; "" si el LLM falla (con aviso en el log)."""


def make_contextualizer(settings: Settings) -> Contextualizer: ...
```

## Comportamiento
1. `document_head(doc, chars)`: `"\n\n".join(p.text for p in doc.pages)[:chars]`.
2. `build_context_prompt`: `CONTEXT_PROMPT.format(...)` con:
   - `head=document_head(doc, head_chars)`;
   - `page=chunk.page`;
   - `page_text` = el `text` de la página de `doc.pages` cuyo `number == chunk.page`, recortado a `window_chars`, o `""` si esa página no existe;
   - `source=doc.source`;
   - `chunk=chunk.text`.
3. `ContextCache`:
   - tabla `contexts (key TEXT PRIMARY KEY, context TEXT NOT NULL)`;
   - `put` hace `INSERT OR REPLACE`;
   - crea la carpeta padre;
   - **una conexión por operación**, con el mismo patrón `closing` + `with conn` que `FtsIndex` (spec 100).
4. `context_for(doc, chunk)`:
   - a. `prompt = build_context_prompt(...)` y `key = cache_key(self._model, prompt)`.
   - b. Si `cache.get(key)` no es `None` → la devuelve **sin llamar al LLM**. Un `""` guardado también cuenta como acierto.
   - c. Si no: `texto = "".join(self._chat.stream([{"role": "user", "content": prompt}]))` y `self._llm_calls += 1`.
   - d. Si `stream` lanza `openai.OpenAIError`: `logger.warning("No pude generar el contexto de %s: %s", chunk.chunk_id, e)` y devuelve `""` **sin guardarlo en la caché**, para reintentarlo la próxima vez. Otras excepciones se propagan.
   - e. Normaliza: `" ".join(texto.split())`, recorta a `max_chars` caracteres y quita los espacios del final. Lo guarda en la caché y lo devuelve.
5. `make_contextualizer(settings)`:
   - `model = settings.contextual_model or settings.llm_model`;
   - `chat = make_chat_model(settings.model_copy(update={"llm_model": model, "llm_max_tokens": settings.contextual_max_tokens, "llm_temperature": 0.0, "llm_thinking": False}))`;
   - devuelve `Contextualizer(chat, model, ContextCache(settings.context_cache_path), head_chars=..., window_chars=..., max_chars=...)` con los valores de `settings`.
6. `logger = logging.getLogger(__name__)`. Ningún test llama a oMLX.

## Tests obligatorios
`tests/index/test_contextualizer.py`. NO cambies los valores esperados.
```python
class FakeChat:
    def __init__(self, reply: str = "Manual del Termia K1, uso diario.", fail: bool = False) -> None:
        self.reply, self.fail = reply, fail
        self.calls: list[list[dict[str, str]]] = []

    def stream(self, messages):
        self.calls.append(list(messages))
        if self.fail:
            raise APIConnectionError(request=httpx.Request("POST", "http://test"))
        yield from [self.reply[:5], self.reply[5:]]

DOC = Document(source="k1.pdf", path=Path("/x/k1.pdf"), sha256="a" * 64, doc_type=<el de PDF>,
               pages=(Page(number=1, text="Manual del hervidor Termia K1."),
                      Page(number=2, text="Uso diario. Llena el depósito.")))
CHUNK = Chunk(chunk_id=make_chunk_id("k1.pdf", 2, 0), source="k1.pdf", doc_sha256="a" * 64,
              page=2, position=0, text="Llena el depósito.")

def make(tmp_path, chat, **kw) -> Contextualizer:
    opts = dict(head_chars=1500, window_chars=3000, max_chars=300) | kw
    return Contextualizer(chat, "m", ContextCache(tmp_path / "sub" / "cache.sqlite3"), **opts)
```
(Usa el valor de `DocType` que corresponde a PDF en `models.py`.)
1. `test_document_head`: `document_head(DOC, 1500) == "Manual del hervidor Termia K1.\n\nUso diario. Llena el depósito."` y `document_head(DOC, 6) == "Manual"`.
2. `test_prompt`: `build_context_prompt(DOC, CHUNK, head_chars=1500, window_chars=5)`:
   - contiene `"<pagina numero=\"2\">\nUso d\n</pagina>"`, `"«k1.pdf»"` y `"<fragmento>\nLlena el depósito.\n</fragmento>"`;
   - empieza por `"<documento>\nManual del hervidor Termia K1."`.
3. `test_genera_y_cachea`:
   - `c = make(tmp_path, chat)`; `c.context_for(DOC, CHUNK) == "Manual del Termia K1, uso diario."`;
   - `len(chat.calls) == 1` y `c.llm_calls == 1`;
   - una segunda llamada devuelve lo mismo con `len(chat.calls) == 1`.
4. `test_cache_persiste`: tras generar con un `Contextualizer`, otro **nuevo** sobre la misma ruta y con un `FakeChat(fail=True)` devuelve `"Manual del Termia K1, uso diario."` sin llamadas.
5. `test_clave_cambia`:
   - con otro modelo (`Contextualizer(chat, "otro", ...)`) sobre la misma caché, hay una llamada nueva;
   - `cache_key("m", "p") != cache_key("otro", "p")` y `cache_key("m", "p") != cache_key("m", "q")`;
   - `len(cache_key("m", "p")) == 64`.
6. `test_normaliza_y_recorta`: con `FakeChat(reply="  Uno\n\n dos   tres  ")`, el resultado es `"Uno dos tres"`. Con `max_chars=7`, el resultado es `"Uno dos"`.
7. `test_error_llm` (con `caplog`):
   - `make(tmp_path, FakeChat(fail=True)).context_for(DOC, CHUNK) == ""`;
   - `"No pude generar el contexto" in caplog.text`;
   - la caché sigue con `count() == 0`.
8. `test_otro_error_se_propaga`: un chat cuyo `stream` lanza `ValueError("x")` → `pytest.raises(ValueError)`.
9. `test_settings` (fixture `settings` de `tests/conftest.py`):
   - `contextual_enabled is False`, `contextual_model == ""`, `contextual_head_chars == 1500`, `contextual_window_chars == 3000`, `contextual_max_chars == 300` y `contextual_max_tokens == 200`;
   - `Settings(data_dir=tmp_path).context_cache_path == tmp_path / "context_cache.sqlite3"`.
10. `test_make_contextualizer` (fixture `settings`): con `monkeypatch.setattr("docuchat.index.contextualizer.make_chat_model", fake)`, donde `fake` guarda los `settings` que recibe:
    - `make_contextualizer(settings.model_copy(update={"contextual_model": "ctx"}))` crea un `Contextualizer`;
    - `fake` recibió `llm_model == "ctx"`, `llm_max_tokens == 200`, `llm_temperature == 0.0` y `llm_thinking is False`;
    - con `contextual_model=""`, recibe `llm_model == settings.llm_model`.

Además, todos los tests actuales siguen pasando sin tocarlos.

## Aceptación
- [ ] `uv run pytest -q tests/index/test_contextualizer.py` → 10 passed
- [ ] `uv run pytest -q` pasa entero (655 + 10 = 665)
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `wc -l src/docuchat/index/contextualizer.py` → menos de 300
- [ ] `git diff --stat src/` solo muestra `config.py` (más el archivo nuevo)

## Fuera de alcance
No conectes el contextualizador al indexador ni a la evaluación (112). No cambies el prompt: su versión forma parte de la clave de la caché. Si lo cambias en el futuro, sube `CONTEXT_PROMPT_VERSION`.
