# Pipeline RAG local con ChromaDB y Sentence Transformers

Código companion reproducible de la receta de StackPractices
[Pipeline RAG local con ChromaDB y Sentence Transformers](https://stackpractices.com/es/recipes/python-rag-chroma-local/).

El repositorio tiene dos mitades: un pipeline pequeño con forma de producción (`local_rag.py`) y el paquete de evidencia usado por el artículo. La evidencia mide retrieval sobre un corpus bilingüe congelado, benchmarka el escalado de ChromaDB sin necesitar un LLM y mide la latencia de generación con Ollama como experimento separado dependiente del hardware. La calidad de retrieval no depende de la generación.

## Estructura

| Ruta | Propósito |
| --- | --- |
| `local_rag.py` | Pipeline persistente con ChromaDB: IDs de chunk estables, reemplazo seguro de documentos, comprobación de compatibilidad del modelo de embeddings y generación local con Ollama |
| `tests/` | Veintidós tests de pytest sobre el pipeline, el ejemplo verbatim de la página y la consistencia de los artefactos derivados de evidencia |
| `examples/` | Ejemplo verbatim de la página, quickstart ejecutable, demo de actualización, guardas de incompatibilidad y comprobación del entorno |
| `data/corpus.jsonl` | Corpus congelado: 20 recetas pareadas de StackPractices, variantes EN y ES, 40 documentos en total |
| `data/gold_queries.jsonl` | Treinta queries etiquetadas con par esperado, idioma de query e idioma objetivo |
| `scripts/evaluate_retrieval.py` | Evaluación chunking × modelo de embeddings; escribe CSVs por query y agregados |
| `scripts/benchmark_scaling.py` | Benchmark de memoria, disco, ingesta y latencia entre 1k y 50k vectores |
| `scripts/benchmark_reranker.py` | Mide si el reranking multilingüe con cross-encoder mejora la configuración 800/100 |
| `scripts/analyze_reranker_shift.py` | Deriva el movimiento de rank query a query y el cambio de MRR al idioma objetivo desde las filas del reranker |
| `scripts/benchmark_generation_latency.py` | Mide latencia end-to-end en frío y en caliente con generación Ollama, limitada a 256 tokens de salida |
| `scripts/generate_visuals.py` | Regenera los SVG bilingües desde los CSV medidos |
| `scripts/write_manifest.py` | Escribe versiones de paquetes, hardware, revisiones de modelos y hashes de archivos |
| `artifacts/` | Salidas medidas usadas en la receta |

## Ejecutarlo

Requisitos: Python 3.12+ y al menos 3 GB libres para los modelos de embeddings. Solo el checkpoint PyTorch de `BAAI/bge-m3` ocupa unos 2,27 GB, y el cross-encoder multilingüe añade unos 470 MB. Las cachés de Windows sin symlinks pueden consumir aproximadamente el doble. Retrieval no necesita Ollama.

```bash
pip install -r requirements.txt
python -m pytest tests -q
python examples/quickstart.py
```

Para la generación opcional, arranca Ollama y descarga primero el modelo pequeño:

```bash
ollama pull qwen2.5:0.5b
python examples/quickstart.py --generate
```

Comprueba la instalación local antes de depurar calidad o disponibilidad de modelos:

```bash
python examples/check_environment.py
```

## Reproducir la evidencia

```bash
python scripts/evaluate_retrieval.py
python scripts/benchmark_scaling.py
python scripts/benchmark_reranker.py
python scripts/analyze_reranker_shift.py
python scripts/benchmark_generation_latency.py  # requiere Ollama y qwen2.5:0.5b
python scripts/generate_visuals.py
python scripts/write_manifest.py
```

La primera evaluación descarga los modelos de embeddings. Los tiempos exactos dependen del hardware; el `artifacts/run-manifest.json` versionado registra la máquina, las versiones de paquetes, las revisiones de modelo y los hashes de entrada de la ejecución publicada.

## Datos medidos de la ejecución publicada

- `hit@5` a nivel de par se saturó en 30/30 para todas las configuraciones de chunking y ambos modelos en este corpus pequeño. Esa métrica sola no puede elegir un tamaño de chunk aquí.
- La métrica más dura, acierto al idioma objetivo, sí separó configuraciones. Con chunks de 800/100 caracteres, `bge-m3` llegó a 30/30 aciertos objetivo y 8/8 en sondas cross-language; MiniLM llegó a 26/30 y 4/8.
- La diferencia de calidad tuvo coste: en la configuración 800/100, la query media fue 6,3 ms con MiniLM frente a 85,4 ms con `bge-m3`, porque incluye la inferencia del embedding de query.
- El reranking multilingüe con cross-encoder reparó parte de la brecha de MiniLM (de 26/30 a 28/30 aciertos al idioma objetivo y de 4/8 a 6/8 cross-language), pero subió la latencia total media de 9,2 ms a 317,2 ms. Con `bge-m3` añadió unos 351 ms por query sin ganancia medida.
- `scripts/benchmark_scaling.py` mide el vector store por separado en un proceso nuevo por tamaño de corpus, incluida la memoria retenida tras borrar la mitad de los vectores.
- El reranking mejoró hit@5 objetivo pero no el orden al idioma objetivo: el MRR objetivo bajó de 0,758 a 0,707 con MiniLM y de 0,801 a 0,753 con `bge-m3`, porque los aciertos correctos bajaron de posición dentro del top five.
- Con retrieval `bge-m3` y `qwen2.5:0.5b` limitado a 256 tokens de salida, la latencia end-to-end en caliente promedió 217 ms (p95 512 ms) en una RTX 5070 Ti; la sonda explícita en frío costó 1,62 s, dominada por la carga del modelo. Ese benchmark mide latencia, no calidad de respuesta.

## Qué se verifica

- Bordes de chunk, validación de overlap e IDs estables deterministas.
- Fingerprints de contenido sobre texto, título, metadata, parámetros de chunking y nombres versionados de colección.
- Actualización de documentos que se encogen sin chunks huérfanos y borrado completo por fuente.
- Adaptación de un callable simple de embeddings a la interfaz de Chroma 1.x.
- No-op al reingestar contenido idéntico.
- Persistencia entre instancias de `PersistentClient`.
- Detección de modelo de embeddings y dimensión incompatibles.
- Filtros por metadata, filas de retrieval normalizadas y formato de contexto.
- Construcción de la petición a Ollama con cliente stub, incluidos seed determinista y límite de tokens de salida.
- El ejemplo verbatim de la página end-to-end con embeddings MiniLM reales.
- Consistencia entre filas crudas de evidencia, outcomes derivados del reranker, totales de latencia de generación y dimensiones de los SVG publicados.

`rag_pipeline.py` es solo un shim de compatibilidad para el nombre original. El código nuevo debe importar `local_rag` directamente.
