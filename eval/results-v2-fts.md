# Resultados de la evaluación

Fecha: 2026-11-23 21:56 · LLM: `Qwen3.6-35B-A3B-6bit` · Embeddings: `Qwen3-Embedding-0.6B-4bit-DWQ`

## Recuperación

Preguntas con respuesta de `eval/questions_v2.jsonl`; MRR sobre los 10 primeros resultados.

| Variante | Chunk | Modo | Chunks | Hit@1 | Hit@5 | MRR@10 | Fallos (top 5) |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| sin_rerank | 500 | hybrid | 99 | 0.629 | 0.900 | 0.738 | p02, p08, i04, i07, i08, i09, i10 |
| sin_rerank | 500 | bm25 | 99 | 0.686 | 0.857 | 0.752 | p01, p02, p05, p08, p09, p10, d10, i02, i04, i08 |
| sin_rerank | 800 | hybrid | 73 | 0.643 | 0.843 | 0.739 | p01, p02, p08, p09, i02, i03, i04, i05, i07, i08, i10 |
| sin_rerank | 800 | bm25 | 73 | 0.686 | 0.814 | 0.745 | p01, p02, p05, p08, p09, p10, d10, i02, i03, i04, i08, i09, i10 |
| sin_rerank | 1200 | hybrid | 70 | 0.643 | 0.857 | 0.741 | p01, p02, p08, p09, i02, i03, i04, i07, i08, i10 |
| sin_rerank | 1200 | bm25 | 70 | 0.700 | 0.829 | 0.753 | p01, p02, p05, p08, p09, p10, d10, i02, i03, i04, i08, i09 |

### Por categoría (chunk 500)

| Categoría | Preguntas | Hit@1 sin_rerank/hybrid | Hit@1 sin_rerank/bm25 |
| --- | ---: | ---: | ---: |
| literal | 10 | 0.800 | 0.900 |
| parafrasis | 10 | 0.400 | 0.300 |
| numerica | 10 | 0.800 | 0.800 |
| distractor | 10 | 0.700 | 0.900 |
| implicita | 10 | 0.100 | 0.100 |
| tabla | 10 | 1.000 | 1.000 |
| profunda | 10 | 0.600 | 0.800 |

## Generación

No ejecutada (--skip-llm).
