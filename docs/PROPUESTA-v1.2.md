# Propuesta v1.2 · Lo que tienen los grandes y a DocuChat le falta

> Documento de análisis para el humano y el cerebro. No es una spec: cada punto se convierte en specs `NNN` siguiendo `docs/BRAIN_PROMPT.md`.
> Fecha: 2026-11-23. Punto de partida: v1.0.1 + fases 8–10 (rerank activo, FTS5) y fases 11–12 ya planificadas (retrieval contextual, OCR).

## Método

1. **Los 3 repos con más estrellas** de los analizados (dato en vivo de la API de GitHub, 2026-11-23):

   | Repo | ⭐ | Enfoque |
   | --- | --- | --- |
   | [open-webui/open-webui](https://github.com/open-webui/open-webui) | 159 351 | Interfaz completa tipo ChatGPT autoalojada, con bases de conocimiento |
   | [Mintplex-Labs/anything-llm](https://github.com/Mintplex-Labs/anything-llm) | 68 560 | App de escritorio "chatea con tus documentos" por workspaces |
   | [zylon-ai/private-gpt](https://github.com/zylon-ai/private-gpt) | 57 642 | API local para construir apps privadas (el "PrivateGPT" original de 2023) |

2. **Qué ofrecen**: README + documentación oficial de RAG, knowledge, chat modes, sync, ingesta y MCP de cada uno.
3. **Qué pide la gente**: las 30 issues con más reacciones de cada repo y las búsquedas de issues sobre RAG/documentos. Es la mejor señal disponible de "lo que resulta útil", aunque los votos de GitHub están sesgados hacia usuarios técnicos.
4. **Cruce con DocuChat**: lectura de `docs/STATE.md`, `docs/ROADMAP-v1.1.md` y del código (`api/routes_api.py`, `ingest/scanner.py`). Se descarta todo lo que ya existe o está planificado.

### Lo que DocuChat ya tiene y no hace falta copiar

Búsqueda híbrida BM25 + vectores con RRF, reranker cross-encoder, citas `[n]` resueltas a documento y página, enlace a la página del PDF, streaming SSE, ingesta incremental, evaluación con juez y categorías. **Open WebUI y AnythingLLM venden exactamente esto como su "RAG avanzado"** (hybrid search + reranking, "Accuracy Optimized" en AnythingLLM). La base técnica está a su nivel; lo que falta es lo que rodea al RAG.

### Huecos confirmados en el código

- `AskRequest` solo tiene `question` y `top_k`: **no hay conversación** ni filtro por documento.
- `scanner.py` solo carga PDF, DOCX, MD y TXT.
- La web no permite subir archivos: solo reindexar la carpeta configurada.
- Una única colección: no se pueden separar clientes o proyectos.
- No hay forma de usar el índice desde otras herramientas (MCP, otras apps).

---

## Las 10 specs propuestas (por prioridad)

Leyenda de coste: 🟢 1–2 specs · 🟡 3 specs · 🔴 4+ specs o dependencia nueva.

### 1. Conversación con memoria y reescritura de la pregunta 🟡

- **Qué**: `/api/ask` acepta el historial. Antes de buscar, el LLM reescribe la última pregunta como una pregunta autónoma ("¿y el K2?" → "¿Cada cuántos usos se limpia el filtro del Termia K2?"). Las conversaciones se guardan en SQLite y la web muestra hilos.
- **De dónde**: Open WebUI lo llama *Retrieval Query Generation* (genera las consultas de búsqueda a partir de la conversación); AnythingLLM pasa el historial al LLM en cada hilo; PrivateGPT acepta `messages` completos.
- **Por qué te sirve**: hoy cada pregunta empieza de cero. En el trabajo real casi nunca se pregunta una vez: "¿qué dice el contrato del precio?" → "¿y la adenda?" → "¿desde cuándo aplica?".
- **Alcance**: módulo nuevo `generation/condense.py` con su propio prompt (no se toca `prompts.py`), `history` en `AskRequest`, tabla `conversations` en SQLite. Flag `conversation_enabled`.
- **Cómo se mide**: 10 preguntas nuevas de categoría `seguimiento` en el dataset v2, que solo se aciertan si se usa el turno anterior.

### 2. Colecciones por cliente o proyecto y filtro por documento 🟡

- **Qué**: cada documento pertenece a una colección (por defecto, su subcarpeta de primer nivel). La búsqueda acepta `collection` y `sources`. En la web, un selector de colección y `#` para limitar la pregunta a un documento concreto.
- **De dónde**: los *workspaces* de AnythingLLM ("no se hablan entre sí para mantener el contexto limpio"); las *Knowledge Bases* y el `#documento` de Open WebUI; `collection` en la API de PrivateGPT. Peticiones: [filtrado por metadatos (AnythingLLM #1858)](https://github.com/Mintplex-Labs/anything-llm/issues/1858), "Search from multiple workspaces", "User Permission Toggle for RAG Document Access".
- **Por qué te sirve**: en una consultora llevas varios clientes a la vez. Mezclar sus documentos en un índice es un riesgo (una respuesta del cliente A con datos del cliente B) y empeora la recuperación, como demuestran los manuales K1/K2/K3 del corpus v2.
- **Alcance**: metadato `collection` en Chroma (`where=`) y columna en FTS5; parámetro en `Searcher`, API y CLI (`docuchat ask --collection acme`). Sin migración costosa: se deriva de `source`.
- **Cómo se mide**: categoría `distractor` del dataset v2 con filtro activado frente a sin filtro.

### 3. Formatos de consultoría: PPTX, XLSX/CSV y correo (EML) 🔴

- **Qué**: loaders nuevos. PPTX: una "página" por diapositiva, con las notas del orador. XLSX/CSV: una página por hoja, filas como tabla Markdown y una línea de cabecera con el número de filas y los nombres de columna. EML: asunto, remitente, fecha y cuerpo.
- **De dónde**: Open WebUI previsualiza e indexa Word, Excel y PowerPoint, y añade un resumen de cada CSV (`ENABLE_RAG_CSV_SUMMARY`) porque "un CSV troceado no sabe cuántas filas tiene". PrivateGPT tiene análisis tabular de serie. En PrivateGPT, "ingest.py on eml throws…" fue de los errores más votados: la gente quería indexar correos.
- **Por qué te sirve**: en consultoría los entregables son PowerPoint y Excel, no PDF. Sin esto, DocuChat no ve la mitad de los documentos de un proyecto.
- **Alcance**: `python-pptx` y `openpyxl` (dependencias nuevas: autorización del humano en `AGENTS.md`); `email` de la stdlib para EML. Un loader por spec. Las citas siguen funcionando: "página" = diapositiva u hoja.
- **Cómo se mide**: `make_samples_v2.py` genera una presentación y una hoja de cálculo, más preguntas de categoría `tabla`.

### 4. Carpeta vigilada y subida desde la web 🟡

- **Qué**: (a) `docuchat serve --watch`: revisa la carpeta cada N segundos y llama a `Indexer.index_folder()`, que ya es incremental. (b) Arrastrar archivos a la página `/documents` los copia a la carpeta y lanza la ingesta.
- **De dónde**: *Incremental directory sync* de Open WebUI (y su herramienta aparte [oikb](https://github.com/open-webui/oikb)); *Automatic Document Sync* de AnythingLLM; `make ingest --watch` de PrivateGPT. Peticiones: ["Auto-Add ALL Docs in a Given Folder" (AnythingLLM #3561)](https://github.com/Mintplex-Labs/anything-llm/issues/3561), "Use System Folder as RAG's Knowledge Base", "How to upload a folder with subfolders" (25 👍), "visual feedback while uploading" en Open WebUI.
- **Por qué te sirve**: apuntas DocuChat a la carpeta del proyecto (o a la sincronizada de OneDrive o SharePoint) y siempre está al día, sin acordarte de reindexar.
- **Alcance**: sondeo con la stdlib (sin `watchdog`), reutilizando `IngestJobs` para no lanzar dos ingestas a la vez. Subida con `UploadFile` (necesita `python-multipart`, que FastAPI pide aparte: autorización).
- **Riesgo**: archivos a medio copiar. Hay que esperar a que el tamaño y la fecha de modificación se estabilicen.

### 5. Modo documento completo ("anclar") 🟢

- **Qué**: marcar documentos como anclados. Su texto entero entra en el contexto, sin trocear, si cabe en `max_context_chars`; si no cabe, se avisa y se usa RAG normal. Opcional: aplicarlo automáticamente a documentos pequeños.
- **De dónde**: *Document Pinning* de AnythingLLM ("para documentos críticos que caben en el contexto"); *Always Use Full Text* de Open WebUI. Peticiones: ["whole/full document mode" (Open WebUI #3129, 39 👍)](https://github.com/open-webui/open-webui/issues/3129), ["Automatic RAG Bypass for Small Documents" (#3828, 27 👍)](https://github.com/open-webui/open-webui/issues/3828), "Full context mode per-user, per-chat" (21 👍).
- **Por qué te sirve**: preguntas como "¿qué riesgos ves en este contrato?" o "¿qué falta en esta propuesta?" necesitan el documento entero, no los 5 trozos más parecidos.
- **Alcance**: las citas siguen funcionando si el texto se inyecta página a página como bloques `[n]`, que es el formato actual de `build_context`.

### 6. Resumen estructurado de un documento 🟡

- **Qué**: `docuchat summarize contrato.pdf` y un botón en `/documents`. Primero un resumen por bloques de páginas (map) y después la síntesis final (reduce), con citas `[n]` a las páginas. Plantillas fijas: resumen ejecutivo, puntos clave, riesgos, fechas y cifras.
- **De dónde**: la herramienta *Summarize Documents* de los agentes de AnythingLLM; los "AI Enhance" y "Notes" de Open WebUI; el *summarize* de PrivateGPT. El caso de Morgan Stanley (resúmenes de informes internos, con evaluación previa) es exactamente esto.
- **Por qué te sirve**: es la tarea número uno de un becario de consultoría: "léete este pliego de 60 páginas y dime lo importante para mañana".
- **Alcance**: módulo `generation/summarize.py` con caché por hash del documento (como la caché del retrieval contextual de la fase 11). El juez de fidelidad (085) puede evaluar los resúmenes.

### 7. Servidor MCP de DocuChat 🟡

- **Qué**: `docuchat mcp` expone las herramientas `search_documents`, `ask_documents`, `list_documents` y `get_page` por el Model Context Protocol (stdio).
- **De dónde**: los tres soportan MCP, como cliente (Open WebUI, AnythingLLM) o como capa para otras apps (PrivateGPT se presenta como backend de Claude Code, Claude Desktop, n8n y VS Code). Petición: "Support Model Context Protocol" en AnythingLLM.
- **Por qué te sirve**: es lo más innovador de la lista. Desde Claude Code, Claude Desktop, Cursor o VS Code puedes preguntar "busca en los documentos del cliente qué dice la especificación del API" sin salir del editor. El índice sigue siendo local.
- **Alcance**: dependencia `mcp` (SDK oficial en Python: autorización). Fino: las herramientas llaman a `Searcher` y `Answerer`, que ya existen. Antes de la spec, el cerebro tiene que leer la documentación del SDK (regla 5).

### 8. Panel de evidencia junto a la respuesta 🟢

- **Qué**: al pulsar una cita `[n]`, un panel lateral muestra el fragmento exacto que se usó (con las palabras de la pregunta resaltadas), su página y la puntuación de rerank, con un botón para abrir el PDF en esa página. En `/documents`, ver el "texto indexado" de cada documento.
- **De dónde**: el *File browser with preview* de Open WebUI, con su pestaña *Indexed text* ("el sitio donde mirar cuando una respuesta no encuentra algo que está en el documento"). Petición: ["Right Pane for Cited Material Display" (AnythingLLM #3738)](https://github.com/Mintplex-Labs/anything-llm/issues/3738), "RAG In-Text Citations like Perplexity" (12 👍).
- **Por qué te sirve**: tu argumento de venta es que cada dato se puede comprobar (el caso Mata v. Avianca). Hoy la cita lleva a la página, pero no al trozo. Con esto, verificar una respuesta pasa de un minuto a 5 segundos.
- **Alcance**: solo plantillas, HTMX y `app.js`; la API ya devuelve el texto de los chunks y `rerank_score`. Sin dependencias.

### 9. Añadir páginas web por URL 🟡

- **Qué**: `docuchat add-url https://…` (y un campo en `/documents`) descarga la página, extrae el texto principal, lo guarda como `.md` en la carpeta de documentos (con la URL y la fecha en la cabecera) y lo indexa. Las citas enlazan a la URL original.
- **De dónde**: Open WebUI (`#https://…` en el chat y *Save to Knowledge*); conector de sitios web de AnythingLLM. Petición: ["Allow to add website URL for RAG in collections" (Open WebUI #6202, 62 👍)](https://github.com/open-webui/open-webui/issues/6202), la petición de RAG más votada después de "better RAG".
- **Por qué te sirve**: normativa pública (BOE, documentación de AWS o Azure, guías del ENS o del RGPD) junto a los documentos privados, y con citas.
- **Alcance**: `httpx` ya está; para extraer el texto, `html.parser` de la stdlib (básico) o `trafilatura` (mucho mejor, pero es una dependencia: decisión del humano). Es la única descarga desde fuera, y la inicia siempre el usuario.

### 10. Exportar respuestas y conversaciones con sus fuentes 🟢

- **Qué**: botón "Exportar" en la web y `--export` en la CLI. Genera Markdown o DOCX con la pregunta, la respuesta, las citas resueltas (documento, página y fragmento) y la fecha.
- **De dónde**: *Import/Export* y *Chat share* de Open WebUI; el agente de generación de documentos y *Save files* de AnythingLLM.
- **Por qué te sirve**: en consultoría lo que no acaba en un entregable no existe. Pegar una respuesta en un informe con sus fuentes ya formateadas ahorra tiempo y deja trazabilidad.
- **Alcance**: `python-docx` ya está en el stack. Depende de la 1 si se exporta una conversación entera; una respuesta suelta se puede exportar sin ella.

---

## Orden sugerido

| Bloque | Specs | Por qué en este orden |
| --- | --- | --- |
| A · Uso diario | 8 → 5 → 1 | La 8 es barata y refuerza el diferencial (verificar). La 5 y la 1 cambian el tipo de preguntas que se pueden hacer. |
| B · Más documentos | 3 → 4 → 9 | Hacen que DocuChat vea los documentos reales de un proyecto. |
| C · Organizar | 2 | Conviene antes de tener muchos documentos de clientes distintos. Si se usa con varios clientes a la vez, adelántala al bloque A. |
| D · Producir | 6 → 10 | Convierten las respuestas en entregables. |
| E · Integrar | 7 | Cuando lo demás esté estable: la herramienta que te diferencia en un portfolio. |

Cada una sigue las reglas de la v1.1: un flag apagado por defecto, comportamiento idéntico con el flag apagado, y una variante o categoría nueva en la evaluación cuando afecte a la calidad.

## Descartadas a propósito

| Idea | Quién la tiene | Por qué no |
| --- | --- | --- |
| RAG agéntico (el modelo decide cuándo buscar con herramientas) | Open WebUI, AnythingLLM, PrivateGPT | Los propios docs de Open WebUI recomiendan desactivarlo con modelos locales pequeños; con oMLX y un modelo de ~8–30B sería menos fiable que el pipeline actual, que ya está medido. Reconsiderar con modelos mayores. |
| Búsqueda web en el chat | Los tres | Rompe la promesa del "100 % local": envía tus preguntas a un buscador externo. La 9 cubre el caso útil con control del usuario. |
| Multiusuario, SSO, roles | Open WebUI, AnythingLLM (lo más votado: "Fine-Grained Access controls", 59 👍) | Es una herramienta personal. Sería otro producto. |
| Voz, imágenes, vídeo | Open WebUI, AnythingLLM | No aportan nada a preguntar sobre documentos. |
| API compatible con OpenAI o Anthropic | PrivateGPT (es su producto) | El servidor MCP (7) da la integración útil con mucho menos código. |
| GraphRAG / grafo de conocimiento | Peticiones en AnythingLLM ("Knowledge Graphs Support", 14 👍) | Coste alto de indexado y fuera del stack. Reevaluar si la categoría `profunda` sigue baja tras el retrieval contextual. |
| Troceado por encabezados con fusión de trozos pequeños | Open WebUI (`CHUNK_MIN_SIZE_TARGET`) | Interesante y medible, pero es calidad interna, no una función visible. Encaja como fase técnica tras la 11, comparándolo con `eval`. |

## Fuentes

- Documentación de Open WebUI: [Features](https://docs.openwebui.com/features/), [Knowledge](https://docs.openwebui.com/features/workspace/knowledge), [RAG](https://docs.openwebui.com/features/chat-conversations/rag/), [MCP](https://docs.openwebui.com/features/extensibility/mcp)
- Documentación de AnythingLLM: [Documentos en el chat](https://docs.anythingllm.com/chatting-with-documents/introduction), [Chat modes](https://docs.anythingllm.com/features/chat-modes), [Automatic document sync](https://docs.anythingllm.com/beta-preview/active-features/live-document-sync), [Summarize documents](https://docs.anythingllm.com/agent/usage/summarize-documents), [MCP](https://docs.anythingllm.com/mcp-compatibility/overview)
- PrivateGPT: [README](https://github.com/zylon-ai/private-gpt), [Ingestion](https://docs.privategpt.dev/api-guide/ingestion), [Messages](https://docs.privategpt.dev/api-guide/messages)
- Issues más votadas: búsqueda `sort:reactions` en los tres repos (2026-11-23); los enlaces concretos están en cada spec.
