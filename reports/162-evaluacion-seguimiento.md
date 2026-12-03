# Informe 162 · Evaluación de preguntas de seguimiento
Estado: COMPLETADA

El cerebro escribió la spec y la implementó en la misma sesión (2026-11-27).

## Cambios
- `eval/questions_seguimiento.jsonl`: 10 preguntas `s01`–`s10` de categoría `seguimiento` sobre samples_v2, cada una con 1 turno de historial. Los documentos, las páginas y las respuestas del historial salen de las preguntas v2 ya verificadas.
- `src/docuchat/evaluation/dataset.py`: `EvalTurn` y `EvalQuestion.history`, con `[]` por defecto.
- `src/docuchat/evaluation/runner.py`: `Rewrite`, `turns_of`, `evaluate_retrieval(rewrite=None)`, y `evaluate_generation` pasa `history` a `ask`.
- `src/docuchat/evaluation/conversation.py` (nuevo): `make_rewriter`, que reescribe con memoria y devuelve `None` sin el flag o sin historial.
- `src/docuchat/evaluation/run.py`: `run_variant` crea el rewriter una vez por variante (286 líneas, menos de 300).
- `src/docuchat/evaluation/variants.py`: `conversacion` y `sin_conversacion`.
- `tests/evaluation/test_seguimiento.py`: 9 tests.

## Verificación
- `uv run pytest -q tests/evaluation/test_seguimiento.py` → 9 passed
- `uv run pytest -q` → 741 passed
- `uv run ruff check .`, `ruff format --check .` y `uv run mypy src` → sin errores

## Decisiones que tomé
- **Archivo aparte en lugar de ampliar `questions_v2.jsonl`.** Los tests de 082, 083 y 103 fijan 80 preguntas y las métricas exactas del v2.
- **La reescritura tiene memoria** por `(pregunta, historial)`: sin ella, cada pregunta se reescribiría una vez por tamaño de chunk y modo (hasta 9 llamadas).

## Bloqueos y dudas
- H11 necesita oMLX encendido: está pendiente medir si `conversacion` mejora `seguimiento` frente a `base` y cuánto tarda.
