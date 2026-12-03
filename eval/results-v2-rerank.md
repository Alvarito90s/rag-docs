# Resultados de la evaluación

Fecha: 2026-11-23 19:19 · LLM: `Qwen3.6-35B-A3B-6bit` · Embeddings: `Qwen3-Embedding-0.6B-4bit-DWQ` · Juez: `Qwen3.6-35B-A3B-6bit`

Nota: el juez es el mismo modelo que responde; la fidelidad es orientativa.

## Recuperación

Preguntas con respuesta de `eval/questions_v2.jsonl`; MRR sobre los 10 primeros resultados.

| Variante | Chunk | Modo | Chunks | Hit@1 | Hit@5 | MRR@10 | Fallos (top 5) |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| base | 500 | hybrid | 99 | 0.643 | 0.900 | 0.748 | p02, p08, i04, i07, i08, i09, i10 |
| base | 500 | vector | 99 | 0.643 | 0.871 | 0.741 | p05, n09, i03, i05, i07, i08, i10, f04, f08 |
| base | 500 | bm25 | 99 | 0.686 | 0.843 | 0.750 | p01, p02, p05, p08, p09, p10, d10, i02, i04, i08, f08 |
| base | 800 | hybrid | 73 | 0.643 | 0.857 | 0.738 | p01, p02, p08, i02, i03, i04, i05, i07, i08, i10 |
| base | 800 | vector | 73 | 0.600 | 0.829 | 0.713 | p05, p08, n09, i02, i03, i05, i07, i08, i09, i10, f04, f08 |
| base | 800 | bm25 | 73 | 0.700 | 0.800 | 0.752 | p01, p02, p05, p08, p09, p10, d10, i02, i03, i04, i07, i08, i10, f08 |
| base | 1200 | hybrid | 70 | 0.643 | 0.857 | 0.738 | p01, p02, p08, i02, i03, i04, i05, i07, i08, i10 |
| base | 1200 | vector | 70 | 0.600 | 0.843 | 0.715 | p05, n09, i02, i03, i05, i07, i08, i09, i10, f04, f08 |
| base | 1200 | bm25 | 70 | 0.700 | 0.814 | 0.753 | p01, p02, p05, p08, p09, p10, d10, i02, i03, i04, i07, i08, f08 |
| rerank | 500 | hybrid | 99 | 0.786 | 0.943 | 0.852 | p02, p10, i08, i09 |
| rerank | 500 | vector | 99 | 0.786 | 0.957 | 0.862 | p02, i05, i09 |
| rerank | 500 | bm25 | 99 | 0.757 | 0.929 | 0.826 | p02, p08, p10, i04, i08 |
| rerank | 800 | hybrid | 73 | 0.814 | 0.957 | 0.871 | p02, i08, i09 |
| rerank | 800 | vector | 73 | 0.814 | 0.957 | 0.873 | p02, i09, i10 |
| rerank | 800 | bm25 | 73 | 0.786 | 0.929 | 0.839 | p01, p02, p08, i04, i08 |
| rerank | 1200 | hybrid | 70 | 0.814 | 0.957 | 0.871 | p02, i08, i09 |
| rerank | 1200 | vector | 70 | 0.814 | 0.957 | 0.873 | p02, i09, i10 |
| rerank | 1200 | bm25 | 70 | 0.786 | 0.929 | 0.839 | p01, p02, p08, i04, i08 |

### Por categoría (chunk 800)

| Categoría | Preguntas | Hit@1 base/hybrid | Hit@1 base/vector | Hit@1 base/bm25 | Hit@1 rerank/hybrid | Hit@1 rerank/vector | Hit@1 rerank/bm25 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| literal | 10 | 0.800 | 0.700 | 0.900 | 1.000 | 1.000 | 1.000 |
| parafrasis | 10 | 0.500 | 0.600 | 0.300 | 0.600 | 0.600 | 0.400 |
| numerica | 10 | 0.700 | 0.600 | 0.800 | 1.000 | 1.000 | 1.000 |
| distractor | 10 | 0.700 | 0.600 | 0.900 | 0.900 | 0.900 | 0.900 |
| implicita | 10 | 0.000 | 0.000 | 0.100 | 0.300 | 0.300 | 0.300 |
| tabla | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| profunda | 10 | 0.800 | 0.700 | 0.900 | 0.900 | 0.900 | 0.900 |

## Generación

Búsqueda híbrida, chunk 800.

### Variante `base`

| Métrica | Valor |
| --- | ---: |
| Preguntas | 80 (70 con respuesta, 10 sin respuesta) |
| Palabras clave correctas | 0.857 |
| Precisión de citas | 0.952 |
| Rechazo correcto | 1.000 |
| Falsos rechazos | 9 |
| Fidelidad (juez) | 0.951 (61 juzgadas, 0 sin juzgar) |
| Primer token (media) | 0.62 s |
| Tiempo total (media) | 0.82 s |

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

Sin respaldo según el juez:
- f02: Las placas solares cubrieron el 38 % de la electricidad consumida en 2025
- f03: La tasa de devoluciones en 2025 fue del 1,9 %
- f10: Si el proveedor resuelve una incidencia crítica fuera de plazo, se le descontará un 5 % de la cuota mensual del mes siguiente; Este descuento no puede superar e…

### Variante `rerank`

| Métrica | Valor |
| --- | ---: |
| Preguntas | 80 (70 con respuesta, 10 sin respuesta) |
| Palabras clave correctas | 0.943 |
| Precisión de citas | 1.000 |
| Rechazo correcto | 1.000 |
| Falsos rechazos | 4 |
| Fidelidad (juez) | 0.955 (66 juzgadas, 0 sin juzgar) |
| Primer token (media) | 1.11 s |
| Tiempo total (media) | 1.30 s |

Fallos:
- p02: No lo sé con la información de los documentos.
- p08: No lo sé con la información de los documentos.
- i08: No lo sé con la información de los documentos.
- i09: No lo sé con la información de los documentos.

Sin respaldo según el juez:
- i07: El teléfono de soporte del K3 Pro es el 900 101 203
- f02: Las placas solares cubrieron el 38 % de la electricidad consumida en 2025
- f03: La tasa de devoluciones en 2025 fue del 1,9 % de los aparatos vendidos
