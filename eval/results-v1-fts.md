# Resultados de la evaluación

Fecha: 2026-11-23 21:56 · LLM: `Qwen3.6-35B-A3B-6bit` · Embeddings: `Qwen3-Embedding-0.6B-4bit-DWQ`

## Recuperación

Preguntas con respuesta de `eval/questions.jsonl`; MRR sobre los 10 primeros resultados.

| Variante | Chunk | Modo | Chunks | Hit@1 | Hit@5 | MRR@10 | Fallos (top 5) |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| sin_rerank | 500 | hybrid | 45 | 0.844 | 1.000 | 0.917 | — |
| sin_rerank | 500 | bm25 | 45 | 0.875 | 0.969 | 0.926 | q03 |
| sin_rerank | 800 | hybrid | 26 | 0.875 | 1.000 | 0.938 | — |
| sin_rerank | 800 | bm25 | 26 | 0.875 | 1.000 | 0.920 | — |
| sin_rerank | 1200 | hybrid | 23 | 0.906 | 1.000 | 0.953 | — |
| sin_rerank | 1200 | bm25 | 23 | 0.875 | 1.000 | 0.923 | — |

## Generación

No ejecutada (--skip-llm).
