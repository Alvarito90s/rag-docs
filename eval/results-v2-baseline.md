# Resultados de la evaluación

Fecha: 2026-11-23 18:07 · LLM: `Qwen3.6-35B-A3B-6bit` · Embeddings: `Qwen3-Embedding-0.6B-4bit-DWQ` · Juez: `Qwen3.6-35B-A3B-6bit`

Nota: el juez es el mismo modelo que responde; la fidelidad es orientativa.

## Recuperación

Preguntas con respuesta de `eval/questions_v2.jsonl`; MRR sobre los 10 primeros resultados.

| Chunk | Modo | Chunks | Hit@1 | Hit@5 | MRR@10 | Fallos (top 5) |
| ---: | --- | ---: | ---: | ---: | ---: | --- |
| 500 | hybrid | 99 | 0.643 | 0.900 | 0.748 | p02, p08, i04, i07, i08, i09, i10 |
| 500 | vector | 99 | 0.643 | 0.871 | 0.741 | p05, n09, i03, i05, i07, i08, i10, f04, f08 |
| 500 | bm25 | 99 | 0.686 | 0.843 | 0.750 | p01, p02, p05, p08, p09, p10, d10, i02, i04, i08, f08 |
| 800 | hybrid | 73 | 0.643 | 0.857 | 0.738 | p01, p02, p08, i02, i03, i04, i05, i07, i08, i10 |
| 800 | vector | 73 | 0.600 | 0.829 | 0.713 | p05, p08, n09, i02, i03, i05, i07, i08, i09, i10, f04, f08 |
| 800 | bm25 | 73 | 0.700 | 0.800 | 0.752 | p01, p02, p05, p08, p09, p10, d10, i02, i03, i04, i07, i08, i10, f08 |
| 1200 | hybrid | 70 | 0.643 | 0.857 | 0.738 | p01, p02, p08, i02, i03, i04, i05, i07, i08, i10 |
| 1200 | vector | 70 | 0.600 | 0.843 | 0.715 | p05, n09, i02, i03, i05, i07, i08, i09, i10, f04, f08 |
| 1200 | bm25 | 70 | 0.700 | 0.814 | 0.753 | p01, p02, p05, p08, p09, p10, d10, i02, i03, i04, i07, i08, f08 |

### Por categoría (chunk 800)

| Categoría | Preguntas | Hit@1 hybrid | Hit@1 vector | Hit@1 bm25 |
| --- | ---: | ---: | ---: | ---: |
| literal | 10 | 0.800 | 0.700 | 0.900 |
| parafrasis | 10 | 0.500 | 0.600 | 0.300 |
| numerica | 10 | 0.700 | 0.600 | 0.800 |
| distractor | 10 | 0.700 | 0.600 | 0.900 |
| implicita | 10 | 0.000 | 0.000 | 0.100 |
| tabla | 10 | 1.000 | 1.000 | 1.000 |
| profunda | 10 | 0.800 | 0.700 | 0.900 |

## Generación

Búsqueda híbrida, chunk 800.

| Métrica | Media | Mín | Máx |
| --- | ---: | ---: | ---: |
| Palabras clave correctas | 0.857 | 0.857 | 0.857 |
| Precisión de citas | 0.958 | 0.952 | 0.968 |
| Rechazo correcto | 1.000 | 1.000 | 1.000 |
| Falsos rechazos | 9.00 | 9 | 9 |
| Fidelidad (juez) | 0.967 | 0.967 | 0.967 |
| Tiempo total (media) | 1.27 s | 1.20 s | 1.32 s |

Pasadas: 3 · Preguntas inestables: —
