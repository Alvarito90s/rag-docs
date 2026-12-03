# 182 · Tablas sin desbordar en móvil
Fase: 18 · Depende de: 181

## Objetivo
Al probar la 180 y la 181 a 375 px, la tabla de `/documents` medía 569 px y hacía que **toda la página** se desplazara en horizontal. La columna de la fecha ISO completa y los nombres largos no caben. La ruta de la carpeta (`Carpeta: /var/folders/…`), que no tiene espacios, tampoco se partía. El fallo viene de la spec 056.

Solo cambia `style.css`:
- en pantallas estrechas, la tabla se desplaza dentro de su propia caja y la página no se mueve;
- los textos `.meta` parten las rutas largas.

## Archivos
- copiar tal cual desde `tasks/assets/182/`: `static/style.css`. El asset trae también `index.html` y `app.js`, sin cambios respecto a la 161, porque los tests de copias exactas comparan los tres juntos.
- cambio autorizado: las copias exactas de `test_evidence.py`, `test_pinned_api.py`, `test_conversation_api.py`, `test_conversations_api.py` y `test_indexed.py` pasan a comparar con `tasks/assets/182/`
- crear: `tests/api/test_style_movil.py`

## Comportamiento
1. `.meta` añade `overflow-wrap: anywhere`.
2. Con `@media (max-width: 640px)`:
   - `table { display: block; overflow-x: auto; }`: la tabla se desplaza dentro de su caja;
   - `td, th { white-space: nowrap; }`: las celdas no se parten letra a letra.
3. En escritorio no cambia nada: a más de 640 px la tabla sigue ocupando el 100 % del ancho.

## Tests obligatorios
`tests/api/test_style_movil.py`:
1. `test_tabla_con_scroll_en_movil`: el bloque `@media (max-width: 640px)` contiene `table { display: block; overflow-x: auto; }`.
2. `test_meta_parte_rutas_largas`: la regla `.meta` lleva `overflow-wrap: anywhere`.

## Aceptación
- [ ] `uv run pytest -q tests/api/test_style_movil.py` → 2 passed
- [ ] `uv run pytest -q` pasa entero (811 + 2 = 813)
- [ ] Navegador a 375 px:
  - en `/documents`, `document.documentElement.scrollWidth` es 375 y la tabla se desplaza dentro de su caja;
  - en `/`, `/indexed/…` y escritorio no hay cambios visibles.
