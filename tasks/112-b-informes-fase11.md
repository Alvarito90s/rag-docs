# 112-b · Informes de 110–112 y tipado del contextualizador
Fase: 11 · Depende de: 112

## Objetivo
El código de 110, 111 y 112 está revisado y es correcto: 675 tests, ruff y mypy limpios, los tests de las specs intactos y el prompt idéntico al de la 111. Pero, **por segunda vez seguida** (ya pasó con 093 y 100–103), se entregó sin informes. Faltan `reports/110-…`, `111-…` y `112-…`.

Además, en `contextualizer.py`, `Contextualizer.__init__` tipa `chat` como `Any`. La spec pedía `ChatModel`. Con `Any`, mypy no comprueba nada del objeto que se pasa.

**Regla para todas las specs a partir de ahora: una spec no está terminada sin su informe en `reports/`.** Escríbelo antes de dar la tarea por hecha.

## Archivos
- crear: `reports/110-campo-context.md`, `reports/111-contextualizador.md`, `reports/112-indexador-contextual.md` y `reports/112-b-informes-fase11.md`
- modificar: `src/docuchat/index/contextualizer.py` (solo el tipo de `chat` y su import)
- modificar: `docs/STATE.md` (fila `report` y una línea de esta spec)

## Comportamiento
1. `contextualizer.py`:
   - `from docuchat.generation.llm_client import ChatModel, make_chat_model`;
   - `chat: ChatModel` en `Contextualizer.__init__`;
   - quita el import de `Any` si ya no se usa.

   Ningún otro cambio. Si mypy se queja, **no** vuelvas a `Any`: explícalo en "Bloqueos" con el mensaje exacto.
2. Cada informe sigue `reports/_TEMPLATE.md`, con los archivos que tocó esa spec y su total de tests: 655 (110), 665 (111) y 675 (112). En "Decisiones que tomé" de la 111, menciona el `chat: Any` y que la 112-b lo corrige.
3. `docs/STATE.md`:
   - la fila `report` pasa a contar los informes que haya de verdad en `reports/` (sin `_TEMPLATE.md`);
   - añade a "Qué falta" la línea `- Spec 112-b completada: informes de 110–112 y chat: ChatModel en el contextualizador.` y `- Pendiente: puerta H5.`.

## Aceptación
- [ ] `ls reports/11[0-2]*.md` → 4 informes
- [ ] `grep -n "Any" src/docuchat/index/contextualizer.py` → sin resultados
- [ ] `uv run pytest -q` → 675 passed
- [ ] `uv run ruff check . && uv run ruff format --check .` y `uv run mypy src` sin errores
- [ ] `git diff --stat tests/` → vacío

## Fuera de alcance
Cualquier otro cambio de código o de tests.
