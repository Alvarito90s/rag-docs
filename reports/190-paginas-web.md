# Informe 190 · Añadir páginas web por URL
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27). Sin dependencias nuevas: `httpx` y `html.parser`; `trafilatura` sigue sin autorizar.

## Cambios
- `src/docuchat/ingest/web_page.py` (nuevo):
  - `decode_html` toma el charset de la cabecera, del `<meta>` o UTF-8;
  - `extract_page` saca el contenido principal (`article`, `main` o `body`) en Markdown, con `#`/`##`, `**h3**`, `- li` y celdas `|`;
  - `web_source_name` arma `web/<host>-<ruta>.md`, con la ruta decodificada y sin acentos;
  - `to_markdown` escribe el título, `Fuente:` y `Descargado:`.
- `src/docuchat/ingest/web_fetch.py` (nuevo):
  - `fetch_page` descarga con `httpx` en streaming, sigue redirecciones, limita el tamaño y solo acepta HTML;
  - errores: `WebFetchError`, y `InvalidURLError` (subclase) para devolver 422.
- `src/docuchat/api/routes_web_pages.py` (nuevo):
  - `add_web_page` hace escritura atómica en `documents_dir/web/` y lanza la ingesta;
  - `POST /api/web` (422/502) y `POST /ui/web` (fragmento `_upload.html`, que se conserva tras la recarga igual que en la 180).
- `src/docuchat/config.py`: `web_max_mb=5`, `web_user_agent="DocuChat-Local/1.2"` y `web_dir="web"`.
- `src/docuchat/api/app.py`: registra el router.
- `templates/documents.html` se copia de `tasks/assets/190/`, con el formulario «Añadir página web».
- Cambio autorizado: las copias exactas de `documents.html` en `test_indexed.py` y `test_upload.py` comparan con `tasks/assets/190/`. `_upload.html` sigue contra la 180.
- Tests:
  - `tests/ingest/test_web_page.py` (8);
  - `tests/api/test_web_pages.py` (12, de ellos 5 del parametrizado).

## Verificación
- `uv run pytest -q` → 833 passed
- ruff, format y `mypy src` → sin errores
- Página real, el artículo «Generación aumentada por recuperación» de la Wikipedia en español, añadida desde `/documents` en la app con modelos falsos:
  - se guarda como `web/es.wikipedia.org-wiki-generacion-aumentada-por-recuperacion.md`;
  - la ingesta da «1 añadidos, 7 sin cambios» y 35 fragmentos;
  - `/indexed/…` muestra el título, la URL de origen y las secciones del artículo.

## Decisiones que tomé
- **Se guarda como `.md` y no como `.html`**: así la URL de origen queda dentro del documento (y en las citas), el loader de Markdown parte por secciones y volver a añadir la URL sobrescribe el mismo archivo.
- **Heurística por atributos, añadida tras la prueba real.** Con la primera versión, el menú de idiomas de Wikipedia («25 idiomas», «العربية», …) se colaba, porque va dentro de `<main>` sin `<nav>`.
  - **Qué se descarta:** elementos con `hidden`, `aria-hidden`, un `role` de navegación o palabras como `menu`, `dropdown`, `portlet` o `toc` en su `class`/`id`. Para cerrarlos bien hace falta una pila de etiquetas abiertas.
  - **Primer intento fallido:** la propia etiqueta `<html>` de Wikipedia lleva clases `vector-feature-…-menu-…` y la página entera quedó vacía.
  - **Salvaguardas:** nunca se aplica a `html`, `body`, `article` ni `main`; las palabras de contenido (`content`, `post`…) rescatan el elemento; y si no queda texto, se repite sin la heurística. Lo cubren dos tests nuevos.
- **El nombre de archivo decodifica la URL y quita los acentos.** En la primera prueba salía `generaci-c3-b3n` (los `%C3%B3` de la URL). Lo cubre un caso más en el test 4.
- **El resumen de ingesta que se ve puede ser el de otra ingesta.** En la primera prueba, la app falsa tenía activa la carpeta vigilada (181), que lanzó su propia ingesta justo después, así que `/documents` mostró el resumen de esa («8 sin cambios»). Es lo esperado: `/documents` muestra el último job. En la segunda prueba, sin vigilancia, salió «1 añadidos».

## Bloqueos y dudas
- Ninguno.
- Límites conocidos, sin `trafilatura`:
  - al final del artículo de Wikipedia se cuelan las categorías;
  - las páginas que pintan su contenido con JavaScript quedan casi vacías (se avisa con «la página no tiene texto» si no queda nada).
