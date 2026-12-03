# DocuChat Local · Guía visual completa de la interfaz web

> Documento pensado para que otro modelo (sin ojos ni ratón) entienda **exactamente** qué ve y qué puede
> hacer una persona en la interfaz web de DocuChat Local, tal como está hoy (v1.2 en curso, última spec
> completada: 190). Está escrito a partir del código real (`src/docuchat/api/templates/`, `static/app.js`,
> `static/style.css`, rutas) y de recorrer la app en el navegador con oMLX encendido el 2026-12-03.
> Todo lo que va entre «comillas latinas» o en `código` es **texto literal** que aparece en pantalla.

---

## 0. Qué es la aplicación, en dos párrafos

DocuChat Local es un RAG 100 % local: indexa una carpeta de documentos (PDF, DOCX, PPTX, XLSX, CSV, EML,
MD, TXT y páginas web guardadas como MD) y responde preguntas en español con un LLM local
(`Qwen3.6-35B-A3B-6bit` servido por oMLX). Cada afirmación de la respuesta lleva una cita `[n]` que apunta
a un documento y una página concretos. Nada sale del ordenador.

La web es deliberadamente sencilla: HTML servido por FastAPI con plantillas Jinja2, un único archivo
`app.js` en JavaScript puro para la página de preguntas y HTMX (local, sin CDN) para la página de
documentos. No hay frameworks, ni iconos, ni imágenes, ni animaciones, ni login. Se sirve en
`http://127.0.0.1:8001` al ejecutar `uv run docuchat serve`.

---

## 1. Mapa de la aplicación

| URL | Qué es | Cómo se llega |
| --- | --- | --- |
| `/` | **Preguntar**: caja de pregunta, respuesta con citas, fuentes y panel de evidencia | Enlace «DocuChat Local» o «Preguntar» de la cabecera |
| `/?c=<id>` | La misma página con una conversación guardada abierta (solo con el modo conversación activado) | Al responder dentro de una conversación, o al pulsar una de la lista |
| `/documents` | **Documentos**: tabla de documentos indexados, botones de ingesta, subida de archivos y añadir página web | Enlace «Documentos» de la cabecera |
| `/indexed/<documento>` | **Texto indexado** de un documento: sus fragmentos tal como los ve la búsqueda | Enlace «Texto indexado» de cada fila de la tabla |
| `/files/<documento>#page=N` | El **archivo original** (p. ej. el PDF abierto en la página N), en pestaña nueva | Citas, fuentes, nombres de la tabla, enlaces «Abrir…» |

No hay más páginas: ni ajustes, ni perfil, ni ayuda, ni página 404 propia (un 404 muestra el JSON crudo de
FastAPI, p. ej. `{"detail":"Documento no indexado"}`).

Títulos de pestaña del navegador: «DocuChat Local» (`/`), «Documentos · DocuChat Local» y
«contrato_servicios.pdf · Texto indexado · DocuChat Local». El idioma de la página es `es`.

---

## 2. Aspecto general (común a todas las páginas)

### 2.1 Estilo

- Minimalista, tipo documento: **fuente del sistema** (San Francisco en Mac, Segoe en Windows) a 16 px,
  interlineado 1,6. Sin iconos, sin logo, sin sombras, sin degradados.
- **Contenido centrado** en una columna de **820 px** de ancho máximo, con 24 px de margen arriba y 16 px a
  los lados. Fuera de esa columna, el fondo liso.
- **Tarjetas**: rectángulos blancos con borde gris muy claro de 1 px y esquinas redondeadas de 8 px. Se
  usan para la caja de texto, la respuesta, el panel de evidencia y cada fragmento del texto indexado.
- **Botones primarios**: relleno azul (`#2563eb`), texto blanco, esquinas redondeadas de 8 px, sin borde.
  Desactivados: semitransparentes (60 %) y cursor de espera.
- **Botón secundario** (solo «Nueva conversación» y «Borrar»): fondo transparente, texto azul, borde gris claro.
- **Enlaces**: azules y subrayados (el estilo por defecto del navegador, con el azul del tema).
- **Texto «meta»**: gris cálido, 14 px. Se usa para datos secundarios (recuento de fragmentos, carpeta,
  pistas, «Buscado como…»). Parte palabras larguísimas (rutas) para no desbordar.
- Colores de estado: **ámbar** para avisos, **rojo** para errores, **verde** para éxito. Siempre como
  color de texto, nunca como caja o banner.
- **Resaltado** (`<mark>`): fondo amarillo pálido con esquinas de 2 px. Se usa en el panel de evidencia y
  para marcar la cita activa.

### 2.2 Paleta exacta

| Variable | Claro | Oscuro | Para qué |
| --- | --- | --- | --- |
| `--bg` | `#fafaf9` blanco roto cálido | `#1c1917` casi negro marrón | fondo de la página |
| `--fg` | `#1c1917` | `#f5f5f4` | texto principal |
| `--muted` | `#78716c` gris piedra | `#a8a29e` | texto meta, cabeceras de fragmento |
| `--accent` | `#2563eb` azul | `#60a5fa` azul claro | botones, enlaces, borde de citas textuales |
| `--card` | `#ffffff` | `#292524` | tarjetas, textarea, select |
| `--border` | `#e7e5e4` | `#44403c` | bordes y separadores |
| `--warn` | `#b45309` ámbar oscuro | `#fbbf24` amarillo | avisos |
| `--error` | `#b91c1c` rojo | `#f87171` rojo claro | errores |
| `--ok` | `#15803d` verde | `#4ade80` verde claro | éxito |
| `--mark` | `#fde68a` amarillo pálido | `#854d0e` ámbar oscuro | resaltado y cita activa |

### 2.3 Modo oscuro

Automático, según la preferencia del sistema operativo (`prefers-color-scheme`). **No hay botón** para
cambiarlo. En oscuro, el fondo es casi negro, las tarjetas gris muy oscuro, el texto blanco roto, los
botones azul claro con texto blanco y el resaltado pasa a fondo ámbar oscuro. Se ve bien y coherente; no
hay elementos que se queden en blanco.

### 2.4 Cabecera

Una franja a todo el ancho con una línea gris fina debajo:

```
DocuChat Local                                              Preguntar   Documentos
```

- Izquierda: «DocuChat Local» en negrita, color del texto, sin subrayar. Lleva a `/`.
- Derecha: dos enlaces azules subrayados, «Preguntar» (`/`) y «Documentos» (`/documents`).
- **No se marca la página actual**: los dos enlaces se ven siempre iguales.

---

## 3. Página «Preguntar» (`/`)

### 3.1 Estado inicial (lo primero que se ve)

```
┌──────────────────────────────────────────────────────────┐
│ Pregunta algo sobre tus documentos…                      │   ← textarea de 3 líneas,
│                                                          │     redimensionable en vertical
└──────────────────────────────────────────────────────────┘
[ Preguntar ]  Responder con [ la búsqueda en todos los documentos ▾ ]
251 fragmentos indexados · Qwen3.6-35B-A3B-6bit                      ← texto meta gris
```

- No hay título de página, ni mensaje de bienvenida, ni ejemplos de preguntas. Debajo de la línea meta la
  página está vacía.
- La textarea ocupa el ancho de la columna; al enfocarla el navegador le pone su anillo de foco.
- **Selector «Responder con»** (desplegable nativo): primera opción «la búsqueda en todos los documentos»
  (por defecto) y luego una opción por documento indexado, en orden alfabético, con el texto
  «el documento completo: apuntes_redes.md», «el documento completo: contrato_servicios.pdf», etc.
- La línea meta dice cuántos fragmentos hay en el índice y qué LLM responde.
- **Si el índice está vacío**: el selector no aparece y, en lugar de la línea meta, sale en ámbar:
  «El índice está vacío. Ve a Documentos e indexa la carpeta.» (con «Documentos» como enlace).

### 3.2 Hacer una pregunta

1. Se escribe en la caja y se pulsa **Enter** o el botón «Preguntar». **Mayús+Enter** inserta un salto
   de línea. Una pregunta vacía o solo con espacios no hace nada.
2. Al instante: el botón pasa a «Pensando…», semitransparente y desactivado. Aparece bajo la línea meta
   una **tarjeta de respuesta vacía** (rectángulo blanco con borde).
3. La respuesta llega **en streaming**: el texto va apareciendo palabra a palabra dentro de la tarjeta,
   como texto plano. Mientras se escribe, las citas `[1]` son texto normal.
4. Al terminar (evento `done`):
   - las citas `[n]` del texto se convierten en **enlaces azules**;
   - aparece debajo el título grande **«Fuentes»**, la pista gris «Pulsa una cita para ver el fragmento
     exacto.» y una **lista numerada** de fuentes, cada una un enlace con el formato
     «manual_cafetera.pdf, p. 7»;
   - el botón vuelve a «Preguntar».
5. Con el modo conversación apagado (el que está activo ahora en el puerto 8001), **la pregunta se queda
   escrita en la caja** tras responder. Una pregunta nueva sustituye por completo la respuesta anterior.

Ejemplo real:

```
┌──────────────────────────────────────────────────────────┐
│ Hay 23 días laborables de vacaciones al año [1]. El      │
│ contrato de servicios cuesta 4.800 euros anuales [5].    │
└──────────────────────────────────────────────────────────┘

Fuentes                                     ← h2 grande, negrita
Pulsa una cita para ver el fragmento exacto.   ← gris pequeño
  1. politica_vacaciones.docx, p. 1
  5. contrato_servicios.pdf, p. 2
```

Detalles importantes de cómo se ve la respuesta:

- **Solo se listan las fuentes citadas**, y conservan el número del bloque de contexto que les dio el
  LLM, así que **la numeración puede tener huecos** (1 y 5 en el ejemplo).
- **El Markdown no se renderiza**: si el LLM escribe `**Página 1:**` o viñetas con `*`, se ven los
  asteriscos tal cual. Los saltos de línea sí se respetan, así que las listas numeradas `1.` `2.` del
  modelo se leen bien.
- Al pasar el ratón por una cita aparece el tooltip nativo «manual_cafetera.pdf, p. 7».

### 3.3 Respuestas sin información («no lo sé»)

Si los documentos no contienen la respuesta, la tarjeta muestra solo:
«No lo sé con la información de los documentos.» No aparecen «Fuentes» ni pista. (También puede pasar con
preguntas de opinión: «¿Qué riesgos ves en este contrato?» devolvió esto en la prueba.)

### 3.4 Avisos y errores bajo la respuesta

- **Avisos en ámbar** (un párrafo, una línea por aviso, debajo de la tarjeta):
  - «Citas sin fuente descartadas: [7], [9]» — el LLM citó bloques que no existían.
  - Avisos del modo «documento completo» (ver 3.6).
- **Errores en rojo**, al final de todo, con el prefijo «Error: »:
  - «Error: APIConnectionError: …» u otro `Tipo: mensaje` si el LLM o los embeddings fallan (por ejemplo
    con oMLX apagado);
  - «Error: HTTP 422» u otro código si la petición se rechaza;
  - «Error: la conexión se cerró sin respuesta» si el stream se corta.
  En caso de error la tarjeta de respuesta puede quedarse vacía o con el texto parcial.

### 3.5 Panel de evidencia (al pulsar una cita o una fuente)

Es la función estrella de la v1.2. **Un clic normal** en una cita `[n]` del texto o en una fuente de la
lista **no abre el PDF**: abre un panel con el fragmento exacto que leyó el LLM.

**En escritorio (ventana de más de 960 px)** la página se reorganiza en dos columnas: el contenido se
ensancha hasta 1240 px, la columna principal queda a la izquierda y aparece a la derecha una tarjeta fija
de **360 px**, separada 24 px. El panel se queda pegado arriba al hacer scroll (sticky) y, si es más largo
que la ventana, tiene su propio scroll.

```
┌───────────────────────────────────────┐   ┌──────────────────────────────┐
│ ¿Qué significa el error E-17…?        │   │ Evidencia                  × │
└───────────────────────────────────────┘   │ [1] · manual_cafetera.pdf ·  │
[Preguntar] Responder con [ … ▾ ]           │ p. 7 · relevancia 0.99       │
251 fragmentos indexados · Qwen…            │ ┃ El código de ▒error▒ E-▒17▒ │
┌───────────────────────────────────────┐   │ ┃ indica que el depósito de   │
│ El código de error E-17 indica que el │   │ ┃ agua está vacío. Verifique… │
│ depósito de agua está vacío ▒[1]▒.    │   │ ┃ …                           │
└───────────────────────────────────────┘   │ Abrir manual_cafetera.pdf en │
Fuentes                                     │ la página 7                  │
  1. ▒manual_cafetera.pdf, p. 7▒            └──────────────────────────────┘
```
(▒…▒ = fondo amarillo de resaltado)

Contenido del panel, de arriba abajo:

1. Cabecera: «Evidencia» (negrita, 18 px) a la izquierda y un **«×»** gris grande a la derecha (se oscurece
   al pasar el ratón). Etiqueta accesible: «Cerrar el panel».
2. Línea meta gris: `[n] · documento · p. N · apartado · relevancia 0.87`. El **apartado** (título de la
   sección, p. ej. «Modelo OSI» en un Markdown) y la **relevancia** (puntuación del reranker, con 2
   decimales) solo salen si existen. En modo «documento completo» no hay relevancia.
3. Si el fragmento tiene contexto, una línea gris en cursiva: «Contexto: Documento «reglamento_romv.pdf».
   REGLAMENTO TÉCNICO…». (Los documentos de ejemplo de `samples/` se indexaron antes de que existiera el
   contexto y no lo muestran; `reglamento_romv.pdf` sí.)
4. **El fragmento**, con sangría y una **barra vertical azul** a la izquierda, respetando sus saltos de
   línea. Las palabras de la pregunta salen **resaltadas en amarillo**: palabras de 4 letras o más (sin
   distinguir tildes ni mayúsculas, ignorando palabras vacías como «para», «sobre», «documento») y
   cualquier número de 2 o más cifras (el «17» de «E-17», «2025»).
5. Enlace azul «Abrir manual_cafetera.pdf en la página 7», que abre el original en pestaña nueva.

Además, **la cita activa queda marcada** con fondo amarillo tanto en el texto (`[1]`) como en la lista de
fuentes. Pulsar otra cita cambia el contenido del panel y el marcado.

**Cerrar el panel**: con «×», con la tecla **Esc** o al hacer otra pregunta. La página vuelve a una sola
columna centrada.

**Abrir el PDF directamente**: Ctrl/Cmd/Mayús/Alt + clic o clic central sobre una cita o fuente abre
`/files/…#page=N` en pestaña nueva, como un enlace normal.

**En pantallas de 960 px o menos** (tablet, móvil) el panel no va al lado: aparece **debajo de la lista de
fuentes**, a todo el ancho, y la página se desplaza suavemente hasta él.

### 3.6 Modo «documento completo» (anclar un documento)

En «Responder con» se elige «el documento completo: X». Entonces no se busca: **el documento entero entra
en el contexto, una página por bloque**, y las citas apuntan a sus páginas. Sirve para preguntas que
necesitan todo el texto («Resume qué dice cada página del contrato»).

- La respuesta y las fuentes se ven igual; las fuentes son páginas del documento elegido
  («contrato_servicios.pdf, p. 1», «… p. 2»…), y el panel de evidencia muestra **la página completa**,
  sin relevancia.
- Si el documento **no cabe** (tope de 24 000 caracteres), se usa la búsqueda normal y salen en ámbar
  bajo la respuesta: ««reglamento_romv.pdf» no cabe entero en el contexto (129900 caracteres; máximo
  24000).» y «Se usa la búsqueda normal.»
- Otros avisos posibles: ««x» no se encuentra en la carpeta de documentos.», ««x» no se pudo leer:
  Tipo.», ««x» no tiene texto.»
- Desde la web solo se puede anclar **un** documento a la vez. El selector conserva su valor entre
  preguntas.

---

## 4. Modo conversación (opcional, apagado por defecto)

Solo existe si la app arranca con `DOCUCHAT_CONVERSATION_ENABLED=true`. **En la instancia actual del
puerto 8001 está apagado**: cada pregunta es independiente, no hay hilo, ni lista de conversaciones, ni
`?c=` en la URL. Lo descrito aquí se comprobó arrancando una segunda instancia con el flag activado.

### 4.1 Qué cambia al preguntar

- Tras una respuesta válida, **la caja se vacía** y la URL pasa a `/?c=<id de 32 caracteres hex>`.
  Recargar la página mantiene la conversación.
- Bajo la línea meta aparece una sección:

```
▸ Conversaciones guardadas                         ← desplegable gris, cerrado por defecto

Conversación                         [ Nueva conversación ]   ← h2 18 px + botón secundario
  1. ¿Qué significa el error E-17 de la cafetera?            ← turnos anteriores: pregunta en negrita
     El código de error E-17 indica que el depósito…         ←   y respuesta en gris, SIN citas [n]

¿Y cómo lo soluciono?                                       ← pregunta actual en negrita
Buscado como: ¿Cómo soluciono el error E-17 de la cafetera? ← gris pequeño
┌──────────────────────────────────────────────┐
│ Para solucionar el error E-17, siga…  [1]    │            ← respuesta actual con citas
└──────────────────────────────────────────────┘
Fuentes …
```

- **«Buscado como: …»**: antes de buscar, el LLM reescribe la pregunta de seguimiento como una pregunta
  autónoma («¿Y cómo lo soluciono?» → «¿Cómo soluciono el error E-17 de la cafetera?»). La línea solo sale
  si la reescritura es distinta de lo escrito.
- El **hilo** (lista numerada) muestra los turnos anteriores; la pregunta en curso y su respuesta con
  citas y fuentes van debajo. Las respuestas del hilo no llevan citas ni enlaces.
- Tras la primera pregunta de una conversación, el encabezado «Conversación» aparece con el hilo aún vacío.
- Las respuestas «no lo sé» o con error **no se guardan** en el hilo.

### 4.2 Conversaciones guardadas

- Al desplegar «▾ Conversaciones guardadas» se ve una lista de filas separadas por líneas finas, la más
  reciente primero (máximo 50). Cada fila: **título** (la primera pregunta, cortada con «…» si no cabe),
  a la derecha la **fecha y turnos** en gris («3/12/26, 10:16 · 2 turnos», «… · 1 turno», con el formato
  de fecha del navegador) y un botón pequeño **«Borrar»**.
- La conversación abierta sale con el título en **negrita**. El título se vuelve azul al pasar el ratón.
- **Pulsar un título** retoma esa conversación: aparece el hilo con todos sus turnos (sin citas ni
  fuentes, porque no se guardan), desaparece la respuesta actual, la URL cambia a `/?c=…` y el cursor se
  coloca en la caja.
- **«Borrar»** pide confirmación con el diálogo nativo del navegador: «¿Borrar la conversación «título»?».
  Si es la abierta, la página vuelve al estado inicial. Si no quedan conversaciones, la sección
  «Conversaciones guardadas» desaparece entera.
- **«Nueva conversación»** vacía el hilo, oculta la respuesta, devuelve la URL a `/` y enfoca la caja.
- Abrir `/?c=<id que no existe>` muestra en rojo «Error: la conversación ya no existe» y la URL vuelve a `/`.
- No se pueden renombrar, buscar ni exportar conversaciones.

---

## 5. Página «Documentos» (`/documents`)

### 5.1 Lo que se ve

```
Documentos indexados                                  ← h1 grande, negrita
Carpeta: samples                                      ← meta gris (ruta de la carpeta vigilada)

[ Actualizar índice ]  [ Reconstruir desde cero ]

Añadir documentos [Elegir archivos] Ningún archivo seleccionado  ☐ Sustituir si ya existen  [ Subir e indexar ]
Añadir página web [https://…          ]  [ Añadir página web ]

Ingesta terminada: 0 añadidos, 0 actualizados, 8 sin cambios, 0 eliminados, 0 con errores.   ← verde

Documento                  Fragmentos   Indexado                      (sin título)
apuntes_redes.md           3            2026-11-23T13:55:40+00:00     Texto indexado
contrato_servicios.pdf     5            2026-11-23T13:55:40+00:00     Texto indexado
…
reglamento_romv.pdf        225          2026-12-03T09:05:48+00:00     Texto indexado
```

- Los dos formularios de añadir no tienen caja ni estilo propio: son controles nativos en línea (el botón
  de archivos es el del sistema) seguidos de botones azules.
- La **tabla** ocupa todo el ancho, con cabecera en negrita y una línea gris bajo cada fila, sin rayado ni
  bordes verticales. Columnas:
  - **Documento**: nombre (ruta relativa, p. ej. `web/es.wikipedia.org-wiki-….md`) como enlace azul que
    abre el original en pestaña nueva;
  - **Fragmentos**: número de chunks;
  - **Indexado**: fecha **ISO cruda en UTC** (`2026-11-23T13:55:40+00:00`), sin formatear;
  - última columna sin título: enlace «Texto indexado» (solo si tiene fragmentos).
- Sin documentos: «No hay documentos indexados.» en lugar de la tabla.
- La línea verde es el **resumen de la última ingesta** desde que arrancó la app (si no hubo ninguna, no
  sale nada). La concordancia es fija: «1 añadidos».
- No hay ordenación, filtro, paginación, ni botón para **borrar** documentos (se borran quitando el
  archivo de la carpeta y actualizando el índice).

### 5.2 Actualizar y reconstruir el índice

- **«Actualizar índice»**: ingesta incremental (solo lo nuevo, cambiado o borrado). La línea de estado
  pasa a «Indexando 0/8…» y luego «Indexando 3/8: manual_cafetera.pdf…», refrescándose sola cada segundo
  (HTMX). Al terminar, **la página entera se recarga** y la tabla y el resumen verde salen actualizados.
- **«Reconstruir desde cero»**: primero un diálogo nativo «¿Borrar el índice y reconstruirlo desde
  cero?». Si se acepta, borra el índice y reindexa todo (con el progreso de antes). Es lento con
  documentos grandes y mientras dura el índice está vacío.
- Si ya hay una ingesta en marcha: en rojo «Ya hay una ingesta en marcha».
- Si falla: en rojo «La ingesta falló: <motivo>».
- Los botones no se desactivan durante la ingesta.

### 5.3 Subir documentos

1. «Elegir archivos» abre el selector del sistema, filtrado a `.csv, .docx, .eml, .md, .pdf, .pptx,
   .txt, .xlsx`. Permite **varios archivos** a la vez. Al elegir, el texto nativo cambia a «3 archivos».
2. Casilla «Sustituir si ya existen» (desmarcada por defecto).
3. «Subir e indexar» (exige al menos un archivo: si no, el navegador muestra su aviso nativo).
4. Debajo de los formularios aparece el resultado:
   - en verde «Subidos: informe.pdf, datos.xlsx.»;
   - una línea roja por archivo rechazado, con el formato «nombre: motivo.». Motivos: «ya existe»,
     «nombre no válido o formato no soportado», «repetido en la subida», «archivo vacío»,
     «supera 50 MB»;
   - en ámbar, si ya había una ingesta en marcha: «Ya hay una ingesta en marcha: pulsa Actualizar índice
     cuando termine.»
5. Si se guardó algo, se lanza sola la ingesta incremental con el progreso de 5.2 y la página se recarga
   al terminar; **el resultado de la subida se sigue mostrando una vez tras la recarga**.

No hay arrastrar y soltar, ni subida de carpetas, ni elección de subcarpeta: todo va a la raíz de la carpeta.

### 5.4 Añadir una página web

1. Se pega una URL en el campo `https://…` (el navegador exige formato de URL con su aviso nativo).
2. «Añadir página web»: el servidor descarga la página, se queda con el contenido principal (sin menús,
   cabecera, pie ni scripts), lo guarda como Markdown en `web/<host-ruta>.md` con título, «Fuente: URL» y
   fecha, y lanza la ingesta.
3. Resultado en la misma zona que la subida:
   - verde «Subidos: web/es.wikipedia.org-wiki-generacion-aumentada.md.» y luego progreso y recarga; el
     documento aparece en la tabla con ese nombre;
   - rojo «<url>: <motivo>.» si falla. Motivos: «HTTP 404», «no es una página HTML (application/pdf)»,
     «supera 5 MB», «no se pudo descargar: ConnectError», «la página no tiene texto», «URL no válida: …».
4. El campo de URL no se vacía tras enviar. Volver a añadir la misma URL actualiza el archivo. Las
   páginas que se pintan con JavaScript quedan casi vacías.

---

## 6. Página «Texto indexado» (`/indexed/<documento>`)

Muestra los fragmentos exactamente como los ve la búsqueda; sirve para diagnosticar por qué una respuesta
no encuentra algo (PDF escaneado sin texto, tabla desordenada…).

```
← Documentos                                                     ← enlace pequeño
reglamento_romv.pdf                                              ← h1 grande
225 fragmentos indexados · abrir el documento                    ← meta, con enlace
Es el texto exacto que ve la búsqueda. Si una respuesta no encuentra algo que está en
el documento, compruébalo aquí.

┌────────────────────────────────────────────────────────────┐
│ p. 1 · fragmento 1                         ← gris, negrita  │
│ Contexto: Documento «reglamento_romv.pdf». REGLAMENTO…      │  ← gris cursiva (si hay)
│ ┃ REGLAMENTO TÉCNICO DE LA RED DE OBSERVACIÓN…              │  ← texto con barra azul
│ ┃ Aprobado por la Comisión Técnica…                         │
└────────────────────────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────┐
│ p. 2 · fragmento 1                                          │
│ …                                                           │
```

- Una tarjeta por fragmento, ordenadas por página y posición. Cabecera «p. N · fragmento M», más
  «· apartado» si lo hay (en Markdown: «p. 1 · fragmento 1 · Modelo OSI»).
- Es una página larga sin paginación ni buscador (225 tarjetas para el reglamento). Se busca con el
  Ctrl+F del navegador. No se puede editar nada.
- Un documento no indexado devuelve el JSON 404 `{"detail":"Documento no indexado"}`.

---

## 7. Documento original (`/files/…`)

Citas, fuentes, nombres de la tabla y los enlaces «Abrir…» abren el archivo original en una pestaña
nueva. Los PDF llevan `#page=N`, así que el visor de PDF del navegador salta a esa página. DOCX, PPTX,
XLSX, EML, etc. se sirven tal cual: según el navegador se descargan o se muestran. (En el navegador
integrado de Claude, el PDF se ofreció como descarga en lugar de abrirse.)

---

## 8. Móvil y tablet

- **≤ 960 px**: el panel de evidencia va debajo de las fuentes y la página se desplaza hasta él.
- **≤ 640 px**: la tabla de documentos se desplaza en horizontal **dentro de su caja** (la página no se
  mueve; comprobado: ancho de página 375 px a 375 px de pantalla) y sus celdas no se parten.
- A 375 px, en «Preguntar», el botón y la etiqueta «Responder con» van en una fila y el selector baja a la
  siguiente, a todo el ancho. La cabecera cabe en una línea.
- A 375 px, en «Documentos», el título ocupa dos líneas y los controles de los formularios se reparten
  como texto corrido: la casilla queda al final de una línea y su texto «Sustituir si ya existen» al
  principio de la siguiente. Funciona, pero no está maquetado para móvil.

---

## 9. Lo que no tiene interfaz

- **Carpeta vigilada** (`docuchat serve --watch` o `DOCUCHAT_WATCH_ENABLED=true`, apagada por defecto):
  indexa sola los archivos que se copian, cambian o borran en la carpeta, comprobando cada 5 s. **No se
  ve en la web**: solo se nota porque la tabla cambia al recargar `/documents` y en el resumen de la
  última ingesta.
- **La API JSON** (`/api/health`, `/api/documents`, `/api/search`, `/api/ingest`, `/api/ask` en
  streaming SSE, `/api/upload`, `/api/web`, `/api/conversations`) y **la CLI** (`docuchat ingest`,
  `search`, `ask --pin`, `serve`) hacen lo mismo sin pantalla. Desde la API o la CLI se pueden anclar
  varios documentos; desde la web, uno.
- No hay: autenticación, ajustes en pantalla (todo va por variables `DOCUCHAT_*`), cambio de modelo,
  cambio de tema, borrar documentos, exportar, copiar respuesta, regenerar, parar la generación,
  valoraciones, ni historial sin el modo conversación.

---

## 10. Particularidades visibles que conviene conocer

1. El Markdown de las respuestas sale crudo (asteriscos visibles).
2. Las fuentes conservan el número de bloque: la lista puede ir «1, 5».
3. Sin modo conversación, la pregunta se queda en la caja y cada pregunta borra la respuesta anterior.
4. En el hilo de conversación, las respuestas pasadas no tienen citas ni fuentes.
5. La cabecera no indica en qué página estás.
6. Las fechas de la tabla son ISO en UTC sin formatear; las de las conversaciones usan el formato local.
7. Los documentos indexados antes de la spec 113 no muestran «Contexto:» (en el panel ni en Texto
   indexado) hasta reindexar con «Reconstruir desde cero».
8. Los diálogos de confirmación («Reconstruir desde cero», «Borrar» conversación) son los nativos del
   navegador.
9. Un 404 muestra JSON crudo, no una página.

---

## 11. Historia: qué spec añadió cada cosa visible

| Spec | Qué añadió a la interfaz |
| --- | --- |
| 056 | Página `/`: caja de pregunta, streaming, citas enlazadas al PDF en su página, lista «Fuentes», aviso de citas inventadas, modo oscuro |
| 057 | Página `/documents`: tabla, «Actualizar índice», «Reconstruir desde cero», progreso con HTMX y recarga al terminar |
| 140 | Panel de evidencia: fragmento exacto con resaltado, apartado, relevancia, enlace al PDF, cita activa, Esc |
| 141 | Página «Texto indexado» y su enlace en la tabla |
| 150 | Selector «Responder con» (documento completo) y avisos en ámbar |
| 160 | Modo conversación: hilo, «Buscado como», «Nueva conversación» (con flag) |
| 161 | Conversaciones guardadas en SQLite, lista desplegable, «Borrar», URL `/?c=<id>` |
| 170–172 | Nuevos formatos que pueden aparecer en la tabla y en las fuentes: PPTX (una página por diapositiva), XLSX/CSV (una página por hoja), EML |
| 180 | Formulario «Añadir documentos» y su resultado |
| 181 | Carpeta vigilada (sin interfaz) |
| 182 | Tabla con scroll propio en móvil y rutas largas que se parten |
| 190 | Formulario «Añadir página web» |

**Todavía no existe** (roadmap v1.2, por si se pregunta): fase 20 colecciones y filtro por documento,
fase 21 resumen estructurado, fase 22 exportar respuestas y conversaciones a Markdown o DOCX, fase 23
servidor MCP.
