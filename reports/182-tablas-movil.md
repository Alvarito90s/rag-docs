# Informe 182 · Tablas sin desbordar en móvil
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27). Corrige el desbordamiento que apareció al probar la fase 18 en móvil y que venía de la spec 056.

## Cambios
- `static/style.css`, copiado de `tasks/assets/182/`:
  - `.meta` lleva `overflow-wrap: anywhere`;
  - con `@media (max-width: 640px)`, `table` pasa a `display: block; overflow-x: auto` y `td, th` a `white-space: nowrap`.
- `tasks/assets/182/` incluye también `index.html` y `app.js`, iguales a los de la 161, porque los tests de copias exactas comparan los tres juntos.
- Cambio autorizado: las copias exactas de `test_evidence.py`, `test_pinned_api.py`, `test_conversation_api.py`, `test_conversations_api.py` y `test_indexed.py` comparan con `tasks/assets/182/`.
- `tests/api/test_style_movil.py` (2).

## Verificación
- `uv run pytest -q` → 813 passed
- ruff y format → sin errores (no se tocó `src/*.py`)
- Navegador a 375 px:
  - `/documents`: la página mide 375 px (antes, 569). La tabla se desplaza dentro de su caja (343 px visibles de 656), y la ruta de la carpeta se parte en dos líneas;
  - `/` y `/indexed/contrato_servicios.pdf`: 375 px, sin desbordamiento.
- Escritorio (873 px): la tabla sigue con `display: table` y ocupa todo el ancho de `main`. No hay cambios visibles.

## Decisiones que tomé
- **Solo CSS, sin tocar `documents.html`.** Un `div` con scroll alrededor de la tabla habría obligado a otra ronda de copias de la plantilla, y `display: block` en la tabla consigue lo mismo en pantallas estrechas.
- **`nowrap` en las celdas**: sin él, en móvil la fecha ISO se partía en varias líneas estrechas. Con scroll horizontal se lee mejor en una sola.

## Bloqueos y dudas
- Ninguno.
