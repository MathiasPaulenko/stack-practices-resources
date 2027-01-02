# Memoización en producción — Harness companion

Matriz de probes ejecutable para [Memoización en producción con Python, JavaScript y Java](https://stackpractices.com/es/recipes/caching/).

El harness comprueba contratos de memoización en producción que son fáciles de afirmar y fáciles de implementar mal:

- igualdad de claves, orden de keywords, claves typed, identidad de objetos y claves mutables
- mutación de valores cacheados y aislamiento mediante copias defensivas
- retención de memoria acotada
- expiración TTL lógica frente a limpieza física
- unificación de cinco misses concurrentes en una sola carga
- comportamiento de fallos async, reintentos tras promesas rechazadas y `computeIfAbsent` recursivo

Ejecuta 25 probes semánticos: 9 en Python, 8 en Node.js y 8 en Java. Son contratos de corrección. Un benchmark separado de coste de copia mide cómo cambia el coste de un hit cuando se clona el resultado para grafos deterministas de objetos tipo JSON de unos 1,2, 8,2 y 64,1 KiB. El benchmark solo respalda esa afirmación de escalado; no es una clasificación de latencia entre runtimes.

## Requisitos

- Python 3.11 o superior
- Node.js 20 o superior
- Java 17 o superior
- No hace falta instalar Maven; usa el Maven wrapper incluido
- No hace falta Redis ni ningún servicio externo

## Ejecutar

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows PowerShell/CMD
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
npm install
python run_probes.py
python -m unittest test_probe_outputs.py
```

`run_probes.py` ejecuta los probes de cada runtime y los tres ejemplos copiables, actualiza las transcripciones en `evidence/` y combina el JSON por runtime en `evidence/results.json` y `evidence/results.csv`. También ejecuta los benchmarks de coste de copia, escribe `evidence/copy-cost.json` y `evidence/copy-cost.csv`, y renderiza los gráficos SVG. Sale con código distinto de cero si falla cualquier probe, ejemplo o benchmark. `test_probe_outputs.py` verifica los artefactos combinados en lugar de depender de afirmaciones copiadas a mano.

La corrida medida usó Python 3.15.2 con cachetools 8.0.5, Node.js v26.13.1 con lru-cache 11.6.4 y Java 21.0.13.1 con Caffeine 3.3.1; el benchmark Java de coste de copia usó JMH 1.37. `methodology.measuredAt` es 2027-01-02. Al regenerar la evidencia se conserva la fecha de medición solo cuando las versiones de runtime y librerías siguen coincidiendo con la metodología registrada; si alguna cambia, el runner marca la nueva corrida con la fecha actual.

## Archivos

| Ruta | Propósito |
| --- | --- |
| `run_probes.py` | Orquesta runtimes, ejemplos, transcripciones, JSON y CSV |
| `test_probe_outputs.py` | Tests oracle para los resultados combinados y las transcripciones de ejemplos |
| `python_probes.py` | Probes Python de claves, mutación, memoria, TTL, concurrencia y async |
| `node_probes.mjs` | Probes JavaScript de object keys, serialización, mutación, TTL, promesas y rechazos |
| `src/main/java/stackpractices/memoization/MemoizationProbes.java` | Probes Java de igualdad, claves/valores mutables, límites, TTL, concurrencia y recursión |
| `benchmark_copy_cost.py` | Benchmark Python de tiempo de copia defensiva |
| `benchmark_copy_cost.mjs` | Benchmark JavaScript de tiempo con `structuredClone` |
| `src/main/java/stackpractices/memoization/CopyCostBenchmark.java` | Benchmark Java de copia de grafos de objetos con JMH |
| `render_copy_cost_svgs.py` | Genera los gráficos SVG localizados para desktop/móvil desde el dataset medido |
| `examples/python_memoize_bounded.py` | Memoizador Python copiable, acotado y con coalescing |
| `examples/js_memoize_bounded.mjs` | Memoizador async JavaScript copiable y acotado |
| `examples/BoundedMemoization.java` | Ejemplo copiable de memoización inmutable con Caffeine |
| `examples/BoundedMemoizationContractTest.java` | Comprobación de contrato que prueba que el ejemplo Java copiable unifica cinco llamadas concurrentes |
| `evidence/*-output.txt` | Transcripciones crudas de probes y ejemplos |
| `evidence/results.json` | Metodología, expectativas, observaciones y detalles legibles por máquina |
| `evidence/results.csv` | Matriz plana para revisión o importación en spreadsheet |
| `evidence/copy-cost.json` | Metodología, entornos, muestras, medianas y tamaños de payload del coste de copia |
| `evidence/copy-cost.csv` | Matriz plana del coste de copia para revisión o importación en spreadsheet |
| `evidence/memoization-copy-cost*.svg` | Visualizaciones localizadas para desktop/móvil generadas desde `copy-cost.json` |
| `requirements.txt` | Dependencias Python pineadas para la corrida medida |
| `package.json` | Declaración de dependencia Node.js |
| `pom.xml` | Dependencias Java y configuración de ejecución |
| `mvnw`, `mvnw.cmd`, `.mvn/` | Maven wrapper; `.mvn/maven.config` mantiene la caché de Maven dentro de este directorio |

## Leer la evidencia

Las salidas útiles son categóricas: conteos de entradas, conteos de loaders, booleanos, nombres de excepciones y tamaños de cleanup. Algunos ejemplos de la matriz medida:

- `python-kwargs-order`: `functoolsEntries=2`; `cachetoolsHashkeyNormalized=True`
- `js-object-identity-key`: la identidad de objeto produjo claves separadas, mientras la serialización estable produjo `loaderCalls=1`
- `java-mutable-key`: mutar el estado de la clave hizo fallar las búsquedas con la referencia original y con un objeto igual
- los tres runtimes redujeron cinco cargas concurrentes ingenuas a una carga unificada
- la expiración TTL ocultó valores en los tres runtimes, mientras la limpieza física fue distinta en cada uno

El dataset de coste de copia responde una pregunta más acotada: cómo cambia el coste de un hit que clona su resultado cuando crece el grafo clonado. Interpreta la serie de hit por referencia como el suelo de medición, no como prueba de que devolver una referencia sea literalmente gratis. Los gráficos dibujan la mediana de siete muestras con barras min–max y usan una escala Y independiente por runtime, así que sirven para comparar el crecimiento dentro de cada runtime, no para ordenar Python, Node.js y Java entre sí. El dataset omite deliberadamente ratios copia/referencia porque dividir por ese suelo produciría múltiplos con una precisión engañosa.

Las salidas exactas pueden cambiar en orden o texto de versión si se mueven dependencias. Los tests oracle comprueban las observaciones semánticas registradas en `evidence/results.json` y los invariantes de escalado de `evidence/copy-cost.json`; no edites esos archivos a mano.
