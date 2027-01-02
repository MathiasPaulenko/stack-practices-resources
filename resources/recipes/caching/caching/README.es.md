# Memoización en producción — Harness companion

Matriz de probes ejecutable para [Memoización en producción con Python, JavaScript y Java](https://stackpractices.com/es/recipes/caching/).

El harness comprueba contratos de memoización en producción que son fáciles de afirmar y fáciles de implementar mal:

- igualdad de claves, orden de keywords, claves typed, identidad de objetos y claves mutables
- mutación de valores cacheados y aislamiento mediante copias defensivas
- retención de memoria acotada
- expiración TTL lógica frente a limpieza física
- unificación de cinco misses concurrentes en una sola carga
- comportamiento de fallos async, reintentos tras promesas rechazadas y `computeIfAbsent` recursivo

Ejecuta 25 probes semánticos: 9 en Python, 8 en Node.js y 8 en Java. Son contratos de corrección, no benchmarks de latencia.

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

`run_probes.py` ejecuta los probes de cada runtime y los tres ejemplos copiables, actualiza las transcripciones en `evidence/` y combina el JSON por runtime en `evidence/results.json` y `evidence/results.csv`. Sale con código distinto de cero si falla cualquier probe o ejemplo. `test_probe_outputs.py` verifica el artefacto combinado en lugar de depender de afirmaciones copiadas a mano.

La corrida medida usó Python 3.15.2 con cachetools 8.0.5, Node.js v26.13.1 con lru-cache 11.6.4 y Java 21.0.13.1 con Caffeine 3.3.1. `methodology.measuredAt` es 2027-01-02. Al regenerar la evidencia se conserva la fecha de medición solo cuando las versiones de runtime y librerías siguen coincidiendo con la metodología registrada; si alguna cambia, el runner marca la nueva corrida con la fecha actual.

## Archivos

| Ruta | Propósito |
| --- | --- |
| `run_probes.py` | Orquesta runtimes, ejemplos, transcripciones, JSON y CSV |
| `test_probe_outputs.py` | Tests oracle para los resultados combinados y las transcripciones de ejemplos |
| `python_probes.py` | Probes Python de claves, mutación, memoria, TTL, concurrencia y async |
| `node_probes.mjs` | Probes JavaScript de object keys, serialización, mutación, TTL, promesas y rechazos |
| `src/main/java/stackpractices/memoization/MemoizationProbes.java` | Probes Java de igualdad, claves/valores mutables, límites, TTL, concurrencia y recursión |
| `examples/python_memoize_bounded.py` | Memoizador Python copiable, acotado y con coalescing |
| `examples/js_memoize_bounded.mjs` | Memoizador async JavaScript copiable y acotado |
| `examples/BoundedMemoization.java` | Ejemplo copiable de memoización inmutable con Caffeine |
| `examples/BoundedMemoizationContractTest.java` | Comprobación de contrato que prueba que el ejemplo Java copiable unifica cinco llamadas concurrentes |
| `evidence/*-output.txt` | Transcripciones crudas de probes y ejemplos |
| `evidence/results.json` | Metodología, expectativas, observaciones y detalles legibles por máquina |
| `evidence/results.csv` | Matriz plana para revisión o importación en spreadsheet |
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

Las salidas exactas pueden cambiar en orden o texto de versión si se mueven dependencias. Los tests oracle comprueban las observaciones semánticas registradas en `evidence/results.json`; no edites ese archivo a mano.
