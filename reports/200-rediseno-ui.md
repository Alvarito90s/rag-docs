# Informe 200 · Rediseño visual de la interfaz web
Estado: COMPLETADA

Encargo directo del humano en el chat (sin spec en `tasks/`). Antes de empezar se le planteó el
bloqueo de las copias exactas. Decidió: (1) rediseñar, copiar los archivos nuevos a `tasks/assets/200/`
y apuntar ahí los tests de copia exacta (solo cambia la ruta de origen), y (2) Markdown con un
parser propio en lugar de descargar marked y DOMPurify.

## Cambios
- `templates/base.html`: cabecera fija con desenfoque, pestañas con `aria-current="page"`, botón de tema (automático → claro → oscuro) y script en `<head>` sin parpadeo; carga `common.js`.
- `templates/_icons.html` (nuevo): sprite SVG con unos 30 iconos. `templates/_macros.html` (nuevo): macros `icon()` y `filetype()`.
- `templates/index.html`: composer unificado (textarea, «Responder con» como chip anclado con «×», botón con spinner y ⏎), línea de estado, sugerencias, pregunta como titular, tarjeta de respuesta con «Copiar respuesta», fuentes en tarjetas, panel de evidencia con cabecera, cuerpo y pie, y panel lateral de conversaciones.
- `templates/documents.html`, `_job.html`, `_upload.html`: cabecera con carpeta y totales, botones desactivados durante la ingesta, barra de progreso, rejilla subida/web con zona de arrastre, tabla con filtro, orden, iconos de formato y `<time>`, y avisos `.callout-*`.
- `templates/indexed.html`: cabecera de diagnóstico, barra fija de búsqueda con contador, tarjetas con etiquetas y «Abrir p. N», botón «Subir».
- `templates/404.html` (nuevo) y `api/errors.py` (nuevo, registrado en `app.py`): 404 en HTML para `/indexed/…` y navegación HTML; `/api`, `/ui`, `/files` y `/static` siguen en JSON.
- `static/style.css`: reescrito con `@layer` y tokens de la tabla del encargo (claro, oscuro y sistema).
- `static/app.js`: streaming renderizado con Markdown en `requestAnimationFrame`, esqueleto de carga, citas en DOM fuera de código y enlaces, también `[1, 3]`; evidencia con chips, relevancia por tramos y scroll al primer `<mark>`.
- `static/markdown.js`, `render.js`, `composer.js`, `conversations.js`, `common.js`, `documents.js`, `indexed.js` (nuevos).
- `tests/api/test_ui_rediseno.py` (nuevo): 13 tests. Siete parametrizados de `wants_html_404`, más 404 HTML en `/indexed`, `/files` y `/api` en JSON, títulos y pestaña activa, scripts servidos, ninguna URL externa y copias exactas de los archivos nuevos.
- `tests/api/test_web.py`, `test_evidence.py`, `test_pinned_api.py`, `test_conversation_api.py`, `test_conversations_api.py`, `test_indexed.py`, `test_upload.py`, `test_web_pages.py`: solo cambia la carpeta de origen de las copias exactas, a `tasks/assets/200/`.
- `tasks/assets/200/`: copia de las 18 plantillas y estáticos (autorizado por el humano).
- `docs/STATE.md`: actualizado.

## Verificación
- `uv run pytest -q`: 812 passed y 34 failed. Todos los fallos cuentan 7 documentos de muestra y aparecen por `samples/reglamento_romv.pdf`, que es nuevo y no está versionado. Con ese PDF apartado un momento: **846 passed**, después se devolvió a su sitio. Ya fallaban antes del rediseño.
- `uv run ruff check .`: sin errores. `uv run ruff format --check .`: todo formateado. `uv run mypy src`: sin errores en 60 archivos.
- Grep de `https?://host.` en plantillas y estáticos: 0 resultados.
- Navegador integrado con modelos falsos y las muestras, en 1440×900 y 375×812, claro y oscuro:
  - Respuesta Markdown con encabezado, listas anidadas, tabla y cita, citas `[n]`, aviso «Citas sin fuente descartadas: [9]», fuentes 1, 3 y 5 con hueco, y evidencia con 2 `<mark>`.
  - «No lo sé» sin fuentes.
  - Conversación: dos turnos, «Buscado como», `?c=<id>`, composer fijo abajo y chip anclado. A 1440 px conviven barra lateral (0–272), hilo (446–862) y evidencia (894–1274) sin solaparse. A 1100 px la barra pasa a cajón. En 375 px, cajón con fondo y «¿Borrar? Sí/No». Un `?c=` inexistente muestra el error y vuelve a `/`.
  - `/documents` en 375 px: `scrollWidth` = 375 y la casilla queda en la misma línea que su texto. Filtro «pdf»: 4 de 8. Orden por fragmentos correcto. Fechas como «3 dic 2026, 10:53».
  - `/indexed/reglamento_romv.pdf`: «estacion» muestra 127 de 225 fragmentos resaltados. `/indexed/no_existe.pdf`: HTTP 404 con la plantilla.
- Playwright MCP no arrancó porque falta Chrome en `/Applications`. Las capturas se hicieron con el navegador integrado.

## Decisiones que tomé
- Sin modo conversación, la pregunta queda en la caja (ningún test lo exige y sirve para reformular), con titular encima de la respuesta y un botón «×» para borrarla.
- Las citas de grupo `[1, 3]` se convierten en píldoras sueltas, coherente con `CITATION_RE` del backend. Las inválidas se quedan como texto neutro.
- Borrado de conversaciones en dos pasos dentro de la fila: ningún test usa `window.confirm`. «Reconstruir desde cero» conserva `hx-confirm` (sigue siendo un diálogo nativo).
- Los iconos de los avisos van en el HTML y no en `mask` CSS con data-URI: así el CSS queda sin URLs. Por eso `#warning` y `#error` reciben un icono y un `<span>` en lugar de `textContent`.
- `app.js` superaba las 300 líneas (regla 2): se repartió en `render.js` y `composer.js`. `app.js` conserva `/api/ask`, `getReader`, `linkCitations`, `showEvidence`, `highlight` y `data-n`, que comprueban los tests.
- Por debajo de 640 px la tabla de documentos mantiene `table { display: block; overflow-x: auto; }` (spec 182).

## Bloqueos y dudas
- Ninguno. `samples/reglamento_romv.pdf` (sin versionar) se movió a la Papelera por decisión del humano. Tras quitarlo: 846 passed, ruff y mypy sin errores.

## Segunda pasada: pruebas y correcciones (2026-12-03)
Pruebas con casos límite de `markdown.js` en Node y de la UI en el navegador integrado: errores
simulados de `/api/ask`, citas con modificadores, Esc, doble envío, ancla, tema, subida real,
página web que falla, barra de progreso, búsqueda con tildes, rutas 404 y modo conversación en
375, 1100 y 1440 px. Fallos encontrados y corregidos:
- `markdown.js`: `***texto***` daba `<strong><em>…</strong></em>` mal anidado; una lista con líneas en blanco entre elementos se partía en varias listas; las URL sueltas no se enlazaban (ahora se enlazan sin la puntuación final ni entidades `&quot;`, y código y enlaces se apartan antes de aplicar `*` y `_`).
- `render.js`/`app.js`: con un error o corte a mitad de respuesta, el texto recibido podía no pintarse (el render esperaba a `requestAnimationFrame`, que no corre con la pestaña en segundo plano). Nuevo `flushRender()`.
- Caché: el navegador mezclaba un `app.js` nuevo con un `render.js` antiguo («flushRender is not defined»). `static_url()` en `routes_web.py` añade `?v=<mtime>` a cada estático; las plantillas la usan en lugar de `url_for`.
- `documents.js`: al fallar «Añadir página web» se vaciaba el campo URL (el servidor responde 200 también con error); ahora solo se vacía si algo se guardó. La zona de arrastre parpadeaba al pasar sobre sus hijos.
- `conversations.js`: el cajón móvil no movía el foco (se quedaba en la caja de pregunta, detrás del fondo) y al cerrarlo con Esc o el fondo no volvía al botón. Las sugerencias no reaparecían tras «Nueva conversación».
- `composer.js`: «Copiado» se anunciaba aunque fallase la copia, y dos pulsaciones seguidas dejaban dos temporizadores.
- Tests nuevos en `test_ui_rediseno.py`: `static_url` y URLs versionadas en la página. `tasks/assets/200/` actualizado.
- Verificación: 848 passed, ruff y mypy sin errores.

