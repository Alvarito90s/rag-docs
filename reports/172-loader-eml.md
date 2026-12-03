# Informe 172 · Loader de correos (EML)
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `src/docuchat/ingest/html_text.py` (nuevo): `html_to_text` con `html.parser`. Descarta `script`, `style`, `head` y `title`, pone una línea por bloque y separa las celdas con `" | "`. La fase 19 lo reutilizará.
- `src/docuchat/ingest/eml_loader.py` (nuevo):
  - `HEADERS` y `message_body`, que usa el texto plano y, si no lo hay, el HTML convertido;
  - `load_eml`: una página con las cabeceras, el cuerpo y `Adjuntos: …`, y el asunto como `heading`.
- `src/docuchat/models.py`: `DocType.EML`.
- `src/docuchat/ingest/scanner.py`: `.eml` en `LOADERS`.
- `tests/ingest/test_eml_loader.py` (6).

## Verificación
- `uv run pytest -q tests/ingest` → 77 passed
- `uv run pytest -q` → 782 passed
- ruff, format y `mypy src` → sin errores
- Ingesta real de los formatos de la fase 17 con `docuchat ingest <carpeta> --dry-run`. La carpeta tenía un `.pptx` de 2 diapositivas con notas, un `.xlsx`, un `.csv` en cp1252 separado por `;` y un `.eml` con adjunto:
  - resultado: 4 documentos, 5 páginas y 0 errores;
  - el texto sale como dicen las specs (por ejemplo, «Partida: Viajes | Importe: 4800 | Fecha: 2026-03-01» y «Adjuntos: contrato.pdf»).

## Decisiones que tomé
- **Corregí el test 4 de la spec tras ejecutarlo.** Comprobaba que no hubiera ningún `<` en el texto, pero la cabecera `De: Marta <marta@example.com>` lo lleva por diseño. Ahora busca etiquetas HTML (`<p>`, `<b>` y `<html>`), y la spec lo explica.
- **Los adjuntos se nombran, pero no se abren**, como dice la spec. Abrirlos requeriría elegir un loader por adjunto y decidir cómo citarlos (¿correo, p. 1?), así que queda para otra spec si hace falta.

## Bloqueos y dudas
- Ninguno.
