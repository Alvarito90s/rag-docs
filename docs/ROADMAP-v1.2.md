# ROADMAP v1.2 · Lo que rodea al RAG

Punto de partida: v1.1.0 (`ecc03da`), con rerank activo, FTS5 y contexto de metadatos por defecto, y 686 tests.
Fuente: `docs/PROPUESTA-v1.2.md`, cuyo orden sugerido se sigue aquí.

Reglas de la v1.1 que siguen vigentes:
- Cada función nueva lleva un flag cuando cambia el comportamiento de la respuesta. Con el flag apagado, todo queda idéntico.
- Cuando algo afecta a la calidad, se mide con una variante o una categoría nueva de la evaluación.
- Los archivos de la web (`templates/` y `static/`) se entregan como assets en `tasks/assets/NNN/`, y un test comprueba que son copias exactas.
- **Ninguna dependencia nueva sin autorización del humano en `AGENTS.md`.** Las que hacen falta se indican en cada bloque.

---

## Bloque A · Uso diario

### Fase 14 · Verificar lo que se responde
- [x] **140 · Panel de evidencia** — `tasks/140-panel-evidencia.md`. Al pulsar una cita `[n]` se abre un panel lateral con:
  - el fragmento exacto, con las palabras de la pregunta resaltadas;
  - la página, el apartado y la relevancia del rerank;
  - un enlace al PDF en esa página.

  El evento `done` de `/api/ask` añade a cada fuente `text`, `context`, `heading` y `rerank_score`.
- [x] **141 · Texto indexado de cada documento** — `tasks/141-texto-indexado.md`. Página `/indexed/{source}` con los fragmentos tal como se indexaron, incluido su contexto, y enlace desde `/documents`. Es donde mirar cuando una respuesta no encuentra algo que está en el documento.
- [x] **H9 · Prueba en el navegador (cerebro)** — hecha el 2026-11-27 con la app real y modelos falsos, porque oMLX estaba apagado. Queda repetirla con oMLX para ver la relevancia del rerank. Qué se probó: preguntar, abrir el panel desde el texto y desde la lista de fuentes, cerrarlo con Esc, comprobar modo oscuro y ancho de móvil, y abrir el texto indexado de un PDF.

### Fase 15 · Documento completo ("anclar")
- [x] **150 · Anclar documentos** — `tasks/150-anclar-documentos.md`, implementada y verificada en el navegador. Un documento anclado entra entero en el contexto, página a página y numerado como bloques `[n]`, si cabe en `context_max_chars`; si no cabe, se avisa y se usa el RAG normal. API: `pinned: list[str]` en `AskRequest`; CLI: `docuchat ask --pin contrato.pdf`. Sin flag global: solo actúa si se pide. Tope propio, `pinned_max_chars=24000`, porque `context_max_chars=6000` solo deja anclar documentos de 1 o 2 páginas.
- [ ] **H10 · Medición**: preguntas de tipo "¿qué riesgos ves en…?" con anclado y sin él, revisadas a mano.

### Fase 16 · Conversación con memoria
- [x] **160 · Reescritura de la pregunta e historial** — `tasks/160-conversacion.md`. Junta las antiguas 160 y 161:
  - `generation/condense.py` reescribe la última pregunta como autónoma;
  - `history` en `/api/ask` y evento `query`;
  - en la web, hilo, «Buscado como» y «Nueva conversación».

  Flag `conversation_enabled=False`. Verificada en el navegador con modelos falsos.
- [x] **161 · Conversaciones en SQLite** — `tasks/161-conversaciones-sqlite.md`, verificada en el navegador con modelos falsos. `data/conversations.sqlite3`, `/api/conversations` (listar, ver, borrar), `conversation_id` en `/api/ask`, lista «Conversaciones guardadas» y `/?c=<id>` en la web. Mismo flag `conversation_enabled`.
- [x] **162 · Evaluación de seguimiento** — `tasks/162-evaluacion-seguimiento.md`. Las preguntas van en `eval/questions_seguimiento.jsonl` y no dentro del dataset v2, para no cambiar los contratos de las specs 082, 083 y 103. Comando de H11: `uv run python eval/run_eval.py --questions eval/questions_seguimiento.jsonl --documents-dir samples_v2 --variants base,conversacion`. Contenido:
  - `EvalQuestion.history` y 10 preguntas de categoría `seguimiento` en el dataset v2, que solo se aciertan usando el turno anterior;
  - variantes `conversacion` y `sin_conversacion`.
- [ ] **H11 · Medición (con oMLX)**: encender `conversation_enabled` por defecto si `seguimiento` mejora y el resto no empeora. La reescritura añade una llamada al LLM por pregunta con historial; hay que medir esa latencia.

## Bloque B · Más documentos (necesita autorización)
### Fase 17 · Más formatos — completada
Dependencias autorizadas en `AGENTS.md` el 2026-11-27: `python-pptx`, `openpyxl` y `python-multipart`.
- [x] **170 · PPTX** — `tasks/170-loader-pptx.md`. Una página por diapositiva, con título, formas, tablas, grupos y notas.
- [x] **171 · XLSX y CSV** — `tasks/171-loader-xlsx-csv.md`. Una página por hoja, y cada fila con sus encabezados.
- [x] **172 · EML** — `tasks/172-loader-eml.md`. Cabeceras, cuerpo (plano o HTML) y nombres de adjuntos. `ingest/html_text.py` se reutilizará en la fase 19.

### Fase 18 · Carpeta vigilada y subida desde la web — completada
- [x] **180 · Subida desde la web** — `tasks/180-subida-web.md`. `POST /api/upload` y formulario en `/documents`. Guarda en `documents_dir` con nombres seguros y escritura atómica, y lanza la ingesta incremental.
- [x] **181 · Carpeta vigilada** — `tasks/181-carpeta-vigilada.md`. Sondeo con la stdlib que espera a que la carpeta se estabilice. Flag `watch_enabled` y `docuchat serve --watch`.
- [x] **182 · Tablas en móvil** — `tasks/182-tablas-movil.md`. La tabla de `/documents` se desplaza dentro de su caja a menos de 640 px y las rutas largas se parten. Solo CSS.

### Fase 19 · Páginas web por URL — completada
- [x] **190 · Añadir páginas web** — `tasks/190-paginas-web.md`. `POST /api/web` y formulario en `/documents`. Se descarga con `httpx`, se extrae el contenido principal con `html.parser` y una heurística de atributos a la manera de readability, y se guarda como `web/<host>-<ruta>.md` con la URL de origen. Sin `trafilatura`.


## Bloque C · Organizar
- Fase 20 · Colecciones y filtro por documento. Medición: `distractor` con filtro activado y sin él.

## Bloque D · Producir
- Fase 21 · Resumen estructurado (map-reduce con caché por hash).
- Fase 22 · Exportar respuestas y conversaciones a Markdown o DOCX.

## Bloque E · Integrar
- Fase 23 · Servidor MCP: **`mcp`** (SDK oficial). Antes de la spec, el cerebro lee la documentación del SDK.
