# 190 · Añadir páginas web por URL
Fase: 19 · Depende de: 180 · Sin dependencias nuevas: `httpx` (ya en el stack) y `html.parser` de la stdlib. `trafilatura` sigue sin autorizar.

## Objetivo
Pegar una URL en `/documents` (o hacer `POST /api/web`) y que su texto entre en el índice como un documento más.

La página se descarga y se queda su contenido principal: `<article>` o `<main>`, sin menús, cabecera, pie ni scripts. Se guarda como Markdown en `documents_dir/web/`, con su título, la URL de origen y la fecha, y después la ingesta incremental la indexa.

- Volver a añadir la misma URL sobrescribe el archivo, así que la página se actualiza.
- Las citas apuntan al `.md` guardado, que incluye la URL de origen.

## Archivos
- crear:
  - `src/docuchat/ingest/web_page.py` (extracción y formato, funciones puras);
  - `src/docuchat/ingest/web_fetch.py` (descarga con `httpx`);
  - `src/docuchat/api/routes_web_pages.py` (`POST /api/web` y `POST /ui/web`).
- modificar:
  - `src/docuchat/config.py` (`web_max_mb`, `web_user_agent` y `web_dir`);
  - `src/docuchat/api/app.py` (registrar el router).
- copiar tal cual desde `tasks/assets/190/`: `templates/documents.html`
- cambio autorizado: las copias exactas de `documents.html` en `test_indexed.py` y `test_upload.py` comparan con `tasks/assets/190/`
- crear: `tests/ingest/test_web_page.py` y `tests/api/test_web_pages.py`

## Interfaz
```python
# config.py
web_max_mb: int = Field(default=5, gt=0)
web_user_agent: str = "DocuChat-Local/1.2"
web_dir: str = "web"                       # subcarpeta de documents_dir

# ingest/web_page.py
def decode_html(content: bytes, header_charset: str | None) -> str: ...
def extract_page(html: str) -> tuple[str, str]: ...          # (título, texto en Markdown)
def web_source_name(url: str, web_dir: str = "web") -> str: ...
def to_markdown(url: str, title: str, text: str, fetched_at: datetime) -> str: ...

# ingest/web_fetch.py
class WebFetchError(Exception): ...
@dataclass(frozen=True)
class FetchedPage:
    url: str            # URL final, tras las redirecciones
    title: str
    text: str
def fetch_page(url: str, settings: Settings, client: httpx.Client | None = None) -> FetchedPage: ...

# api/routes_web_pages.py
def add_web_page(services: Services, url: str, ingest: bool) -> dict[str, object]: ...
```

## Comportamiento
1. `decode_html(content, header_charset)`:
   - usa el charset de la cabecera HTTP si lo hay;
   - si no, el de `<meta charset=…>` o `<meta … content="…charset=…">` en los primeros 2048 bytes;
   - si no, UTF-8;
   - decodifica con `errors="replace"`. Un charset desconocido (`LookupError`) cae a UTF-8.
2. `extract_page(html)`, con `HTMLParser`:
   - **título**: el de `<title>` o, si no hay, el primer `<h1>`, sin espacios repetidos. Puede quedar `""`;
   - **se descarta** siempre el contenido de `head`, `script`, `style`, `noscript`, `template`, `svg`, `iframe`, `nav`, `aside` y `form`. `header` y `footer` solo se descartan **fuera** de `<article>`/`<main>`, porque muchos artículos llevan su `h1` dentro de un `<header>` propio;
   - **también se descartan por atributos**, a la manera de readability, porque muchos sitios no usan `<nav>` (por ejemplo, el menú de idiomas de Wikipedia, que va dentro de `<main>`). Se descarta cualquier elemento que no sea `html`, `body`, `article` ni `main` si cumple una de estas condiciones:
     - tiene `hidden` o `aria-hidden="true"`;
     - tiene un `role` de navegación (`navigation`, `banner`, `contentinfo`, `complementary`, `search` o `menu`);
     - alguna palabra de su `class`/`id` es `nav`, `menu`, `dropdown`, `sidebar`, `breadcrumb`, `cookie`, `share`, `social`, `portlet`, `toc`, `editsection`, `skip`, `popup` o `modal`, salvo que tenga también `content`, `article`, `main`, `body`, `post`, `entry` o `text`;
   - para cerrar bien lo descartado se lleva una pila de etiquetas abiertas, sin contar las vacías (`br`, `input`, `img`…);
   - si con los atributos no queda texto, se repite sin mirarlos;
   - **contenido principal**: el texto dentro de `<article>`, si no hay `<main>`, y si no hay ninguno, todo el `<body>`;
   - **Markdown**: `h1` → línea `# …`, `h2` → `## …` y `h3`–`h6` → línea en negrita `**…**`. Así el loader de Markdown parte por secciones `#`/`##`;
   - `li` → línea `- …`, `p`, `div`, `br`, `tr`, `blockquote` y `section` → saltos de línea, y `td`/`th` → `" | "`;
   - el resultado pasa por `normalize_whitespace`.
3. `web_source_name(url, web_dir)`:
   - toma el host en minúsculas y la ruta **decodificada** (`unquote`), sin la consulta ni el fragmento, y le quita los acentos (NFKD sin marcas combinantes);
   - cada tramo que no sea `[a-z0-9.]` pasa a `-`, y se quitan los `-` de los extremos;
   - se corta a 80 caracteres y queda `"{web_dir}/{slug}.md"`. Por ejemplo, `https://Ejemplo.com/blog/Mi-Post?x=1#a` → `web/ejemplo.com-blog-mi-post.md`, `https://a.com/` → `web/a.com.md`, y `…/wiki/Generaci%C3%B3n_aumentada` → `web/es.wikipedia.org-wiki-generacion-aumentada.md`.
4. `to_markdown(url, title, text, fetched_at)` devuelve `# {título o url}\n\nFuente: {url}\nDescargado: {fecha ISO}\n\n{texto}\n`.
5. `fetch_page`:
   - solo acepta `http` y `https` con host. Si no, lanza `InvalidURLError("URL no válida: …")`, una subclase de `WebFetchError` que permite a la API responder 422 en lugar de 502;
   - hace `GET` con `follow_redirects=True`, `timeout=settings.request_timeout` y la cabecera `User-Agent: settings.web_user_agent`;
   - lee en streaming como mucho `web_max_mb` MB. Lanza `WebFetchError` en estos casos:
     - estado ≥ 400 → «HTTP {código}»;
     - tipo que no es `text/html` ni `application/xhtml+xml` → «no es una página HTML ({tipo})»;
     - más grande que el máximo → «supera {N} MB»;
     - error de red → «no se pudo descargar: {tipo}»;
     - página sin texto → «la página no tiene texto»;
   - devuelve la URL final (`response.url`), el título y el texto.
6. `add_web_page(services, url, ingest)`:
   - descarga la página, calcula `source = web_source_name(page.url, settings.web_dir)` y escribe `to_markdown(...)` en `documents_dir/source`. La escritura es atómica, con `.{nombre}.part` y `os.replace`, y crea la subcarpeta si hace falta;
   - si `ingest` es cierto, lanza la ingesta igual que la 180 (`message` si ya hay una en marcha);
   - devuelve `{"source", "title", "url", "chars", "job", "message"}`.
7. `POST /api/web` (JSON `{url, ingest=true}`) devuelve ese diccionario. Si falla `WebFetchError`, responde 502 con el motivo, o 422 si la URL no es válida.
8. `POST /ui/web` (formulario con `url`) devuelve `_upload.html`:
   - si va bien, con `saved=[source]`, y además guarda el resultado en `services.last_upload` si se lanzó un job, igual que en la 180;
   - si falla, con `skipped=[(url, motivo)]`, y responde 200 para que HTMX lo pinte.
9. `documents.html` (asset 190): bajo el formulario de subida, otro formulario con:
   - `hx-post="/ui/web"`, `hx-target="#upload-result"` y `hx-swap="outerHTML"`;
   - `<input type="url" name="url" required placeholder="https://…">`;
   - el botón «Añadir página web».

## Tests obligatorios
`tests/ingest/test_web_page.py`:
1. `test_extract_article`: con `<nav>`, `<header>`, `<script>`, `<footer>` y un `<article>`, el texto contiene solo el del artículo, y el título es el de `<title>`.
2. `test_markdown`: `h1`/`h2`/`h3` dan `# A`, `## B` y `**C**`, y `li` da `- x`. Cargado con `load_markdown` tras `to_markdown`, sale una sección con `heading == "B"`.
3. `test_sin_article`: sin `<article>` ni `<main>`, se usa el body sin la `nav`; sin `<title>`, el título es el primer `h1`.
4. `test_web_source_name`: los dos ejemplos de arriba, y una URL muy larga da un nombre de 80 caracteres o menos más `.md`.
5. `test_to_markdown`: empieza por `# Título\n\nFuente: https://a.com/x\nDescargado: 2026-11-27`.
6. `test_decode_html`: con charset en la cabecera, con `<meta charset="windows-1252">` (`é` en cp1252) y sin ninguno (UTF-8).

15. `test_heuristica_atributos`: dentro de `<main>`, se descarta el menú `vector-dropdown mw-portlet-lang`, lo que tiene `aria-hidden`, `role="navigation"` y un `<input class="menu">` vacío. Se conserva `page-content-with-sidebar`, y las clases de `<html>` no cuentan.
16. `test_sin_texto_repite_sin_atributos`: si todo el texto está en un `div class="menu"`, se devuelve igual.

`tests/api/test_web_pages.py` (descargas con `httpx.MockTransport`, sin red):
7. `test_fetch_ok`: una redirección 301 a `/final` y una respuesta HTML dan `url` terminada en `/final`, con su título y su texto.
8. `test_fetch_errores`, parametrizado:
   - `ftp://a.com` y `notaurl` → «URL no válida»;
   - 404 → «HTTP 404»;
   - `application/pdf` → «no es una página HTML»;
   - un cuerpo más grande que el máximo → «supera».
9. `test_api_web`: con `fetch_page` simulado, `POST /api/web` guarda `documents_dir/web/ejemplo.com-blog.md`, que contiene `Fuente:`, y devuelve el `source` y un job. Al esperar el job, `/api/documents` incluye el `source`.
10. `test_api_web_error`: un `WebFetchError` da 502 con el motivo, y una URL no válida da 422.
11. `test_ui_web`: si va bien, el fragmento dice «Subidos: web/…»; si falla, devuelve 200 con el motivo.
12. `test_documents_formulario_web`: `/documents` contiene `hx-post="/ui/web"` y `type="url"`.
13. `test_copias_exactas_190`: `documents.html` es copia exacta de `tasks/assets/190/`.
14. `test_defaults`: `web_max_mb == 5`, `web_dir == "web"` y el `User-Agent` empieza por `DocuChat-Local`.

## Aceptación
- [ ] `uv run pytest -q tests/ingest/test_web_page.py tests/api/test_web_pages.py` pasa (16 funciones; el test 8 tiene 5 casos: 20 ítems)
- [ ] `uv run pytest -q` pasa entero
- [ ] ruff, format y mypy sin errores
- [ ] Prueba real: añadir una página pública desde `/documents` (con modelos falsos) y ver su `.md` en `web/` y en la lista

## Fuera de alcance
- No se ejecuta JavaScript: una página que pinta su contenido con JS se queda casi vacía, y se avisa con «la página no tiene texto» si no queda nada.
- No se rastrean enlaces ni sitios enteros: una URL es un documento.
- No se refrescan las páginas de forma periódica: se vuelven a añadir a mano.
- No se consulta `robots.txt`: es una descarga puntual que pide el usuario, como abrir la página en el navegador.
