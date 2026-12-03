# 172 · Loader de correos (EML)
Fase: 17 · Depende de: 171 · Sin dependencias nuevas (`email` y `html.parser` de la stdlib)

## Objetivo
Indexar correos guardados como `.eml`. Cada correo es una página con:
- las cabeceras útiles (asunto, remitente, destinatarios y fecha), para que se pueda preguntar «¿qué me escribió Marta sobre la renovación?»;
- el cuerpo;
- la lista de adjuntos, que no se indexan.

El conversor de HTML a texto va en un módulo propio, porque la fase 19 (páginas por URL) lo reutilizará.

## Archivos
- crear: `src/docuchat/ingest/html_text.py` y `src/docuchat/ingest/eml_loader.py`
- modificar:
  - `src/docuchat/models.py` (`DocType.EML = "eml"`);
  - `src/docuchat/ingest/scanner.py` (`.eml` en `LOADERS`).
- crear: `tests/ingest/test_eml_loader.py`

## Interfaz
```python
# html_text.py
def html_to_text(html: str) -> str: ...

# eml_loader.py
HEADERS: tuple[tuple[str, str], ...]  # (cabecera, etiqueta): Subject→Asunto, From→De, To→Para, Cc→CC, Date→Fecha
def load_eml(path: Path) -> list[Page]: ...
```

## Comportamiento
1. `html_to_text` (con `html.parser.HTMLParser`):
   - descarta el contenido de `script`, `style`, `head` y `title`;
   - las etiquetas de bloque (`p`, `div`, `br`, `li`, `tr`, `h1`–`h6`, `table`, `ul`, `ol` y `blockquote`) generan saltos de línea, y `td`/`th` generan `" | "`;
   - convierte las entidades (`convert_charrefs=True`);
   - el resultado pasa por `normalize_whitespace`.
2. `load_eml`:
   - lee el archivo con `BytesParser(policy=policy.default)`;
   - las cabeceras presentes dan las líneas `Asunto: …`, `De: …`, `Para: …`, `CC: …` y `Fecha: …`, en ese orden;
   - el cuerpo es `msg.get_body(preferencelist=("plain", "html"))`: si es HTML, pasa por `html_to_text`, y si no hay cuerpo, queda vacío;
   - si hay adjuntos con nombre (`iter_attachments()`), se añade al final la línea `Adjuntos: a.pdf, b.xlsx`;
   - las partes se unen con `"\n\n"`, y la página es `number=1`, con el asunto como `heading` (o `None`);
   - si no hay cuerpo, ni asunto, ni adjuntos, devuelve `[]`.

## Tests obligatorios
`tests/ingest/test_eml_loader.py`. Los correos se crean en `tmp_path` con `email.message.EmailMessage`.
1. `test_html_to_text`: `<html><head><style>x{}</style></head><body><p>Hola&nbsp;<b>Marta</b></p><table><tr><td>a</td><td>b</td></tr></table><script>no()</script></body></html>` contiene `Hola` y `Marta`, y una línea con `a | b`. No contiene `x{}` ni `no()`.
2. `test_texto_plano`: un correo con asunto «Renovación», remitente y fecha empieza por `Asunto: Renovación` y contiene el cuerpo. Su `heading` es «Renovación».
3. `test_prefiere_plano`: un correo con alternativa de texto plano y HTML usa el texto plano.
4. `test_solo_html`: un correo solo con HTML da el texto sin etiquetas (`<p>`, `<b>` y `<html>`; no vale buscar `<` porque la cabecera `De:` lleva `<correo>`).
5. `test_adjuntos`: un correo con un adjunto `informe.pdf` termina en `Adjuntos: informe.pdf`, y los bytes del adjunto no aparecen en el texto.
6. `test_scanner_eml`: `load_document` da `DocType.EML`.

## Aceptación
- [ ] `uv run pytest -q tests/ingest/test_eml_loader.py` → 6 passed
- [ ] `uv run pytest -q` pasa entero (776 + 6 = 782)
- [ ] ruff, format y mypy sin errores

## Fuera de alcance
- No se indexan los adjuntos: se nombran, pero no se abren. Para indexarlos hay que guardarlos en la carpeta.
- No se leen `.msg` (Outlook) ni buzones `.mbox`.
- No se agrupan los hilos de correo.
