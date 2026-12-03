# Resultados de la evaluación

Fecha: 2026-11-23 17:53 · LLM: `Qwen3.6-35B-A3B-6bit` · Embeddings: `Qwen3-Embedding-0.6B-4bit-DWQ`

## Recuperación

Preguntas con respuesta de `eval/questions_v2.jsonl`; MRR sobre los 10 primeros resultados.

| Chunk | Modo | Chunks | Hit@1 | Hit@5 | MRR@10 | Fallos (top 5) |
| ---: | --- | ---: | ---: | ---: | ---: | --- |
| 800 | hybrid | 73 | 0.643 | 0.857 | 0.738 | p01, p02, p08, i02, i03, i04, i05, i07, i08, i10 |
| 800 | vector | 73 | 0.600 | 0.829 | 0.713 | p05, p08, n09, i02, i03, i05, i07, i08, i09, i10, f04, f08 |
| 800 | bm25 | 73 | 0.700 | 0.800 | 0.752 | p01, p02, p05, p08, p09, p10, d10, i02, i03, i04, i07, i08, i10, f08 |

### Por categoría (chunk 800)

| Categoría | Preguntas | Hit@1 hybrid | Hit@1 vector | Hit@1 bm25 | Palabras clave |
| --- | ---: | ---: | ---: | ---: | ---: |
| literal | 10 | 0.800 | 0.700 | 0.900 | 1.000 |
| parafrasis | 10 | 0.500 | 0.600 | 0.300 | 0.700 |
| numerica | 10 | 0.700 | 0.600 | 0.800 | 1.000 |
| distractor | 10 | 0.700 | 0.600 | 0.900 | 1.000 |
| implicita | 10 | 0.000 | 0.000 | 0.100 | 0.300 |
| tabla | 10 | 1.000 | 1.000 | 1.000 | 1.000 |
| profunda | 10 | 0.800 | 0.700 | 0.900 | 1.000 |

## Generación

Búsqueda híbrida, chunk 800.

| Métrica | Valor |
| --- | ---: |
| Preguntas | 80 (70 con respuesta, 10 sin respuesta) |
| Palabras clave correctas | 0.857 |
| Precisión de citas | 0.938 |
| Rechazo correcto | 1.000 |
| Falsos rechazos | 9 |
| Primer token (media) | 0.55 s |
| Tiempo total (media) | 0.84 s |

Fallos:
- p01: No lo sé con la información de los documentos.
- p02: No lo sé con la información de los documentos.
- p08: No lo sé con la información de los documentos.
- i02: No lo sé con la información de los documentos.
- i03: Cada 120 usos [4].
- i04: No lo sé con la información de los documentos.
- i05: No lo sé con la información de los documentos.
- i07: No lo sé con la información de los documentos.
- i08: No lo sé con la información de los documentos.
- i10: No lo sé con la información de los documentos.
