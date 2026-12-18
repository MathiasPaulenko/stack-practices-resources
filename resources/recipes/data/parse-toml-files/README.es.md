# Parse TOML Files — laboratorio cross-runtime

Companion reproducible de la receta de StackPractices sobre parsear y escribir TOML. Las mismas fixtures pasan por Python (`tomllib`, `tomli-w`, `tomlkit`), JavaScript (`smol-toml`) y Java (`tomlj` + Jackson `TomlMapper`). Las transcripciones crudas y la matriz generada están en `results/`.

No es un benchmark de velocidad. Mide comportamiento: dónde terminan las claves de una tabla, qué parser informa línea y columna, cuántos errores vuelven en una pasada, qué pasa con enteros grandes y si los comentarios sobreviven a una reescritura.

## Estructura

- `fixtures/valid.toml`: configuración válida compartida de un servicio.
- `fixtures/ownership-trap.toml`: claves que parecen de raíz pero pertenecen a la última tabla o entrada de array.
- `fixtures/commented.toml`: fixture de round-trip con comentarios y formato.
- `fixtures/duplicate-key.toml`, `unterminated.toml` y `multi-error.toml`: sondas de fallos de parseo.
- `fixtures/types.toml`, `big-int.toml` y `proto.toml`: sondas de tipos, rango de enteros y claves especiales.
- `fixtures/dotted-keys.toml` y `literal-strings.toml`: sondas de sintaxis para dotted keys y strings literales/escapados.
- `fixtures/inline-table-v1-1.toml`: sonda de inline table TOML 1.1 con saltos de línea y coma final.
- `examples/`: ejemplos copiables de lectura/escritura usados verbatim en la receta.
- `runners/`: sondas de comportamiento para Python y Node.js.
- `java-src/TomlQuickstart.java`: ejemplo Java copiable usado verbatim en la receta.
- `java-src/TomlLab.java`: sonda de comportamiento de Java.
- `scripts/run_experiment.py`: ejecuta la matriz completa y escribe `results/runs.json` más una transcripción por corrida.
- `scripts/build_matrix.py`: regenera `results/matrix.json` y las matrices SVG.
- `scripts/test-evidence.py`: chequeos de regresión de las afirmaciones medidas.

## Ejecutarlo

Dependencias de Python:

```bash
python -m pip install -r requirements.txt
```

Dependencias de Node:

```bash
npm ci
```

Java requiere JDK 21 y Maven 3.9+. Si `mvn` no está en `PATH`, apunta `MAVEN_CMD` al ejecutable de Maven antes de correr el harness. En Windows normalmente es `mvn.cmd`.

```bash
python scripts/run_experiment.py
python scripts/build_matrix.py
python scripts/test-evidence.py
```

La corrida medida del 2026-12-18 usó Python 3.15.2, tomli-w 1.2.0, tomlkit 0.15.2, Node.js 26.13.1, smol-toml 1.9.1, Java 21, Maven 3.9.11, tomlj 2.2.0 y Jackson dataformat TOML 2.22.4.

## Fechado de evidencia y procedencia

`results/runs.json` lleva `methodology.measuredAt`: la fecha de la medición original. `run_experiment.py` la escribe una sola vez y nunca la sobrescribe en re-corridas, así la re-verificación reproduce artefactos byte-idénticos y la fecha sigue significando "cuándo se midió esta evidencia por primera vez". Borrar `results/` y empezar de cero cuenta como una medición nueva y estampa una fecha nueva. `build_matrix.py` lee la fecha desde `runs.json`; ninguna fecha está hardcodeada en los renderers.

La fixture de clave duplicada citada inline en la receta es `fixtures/duplicate-key.toml`, byte a byte. Los mensajes de error que la receta cita para ella salen verbatim de `results/python-parse-duplicate-key.txt`, `results/node-parse-duplicate-key.txt` y `results/java-parse-duplicate-key.txt`. `test-evidence.py` fija el contenido de la fixture, esos mensajes, y cruza cada fila de `runs.json` contra su transcripción cruda.

## Ejemplos quickstart

Desde este directorio:

```bash
python examples/python_read_write.py
python examples/python_edit_comments.py
node examples/node_read_write.mjs
mvn -q compile exec:java -Dexec.mainClass=TomlQuickstart
```

Cada ejemplo lee `fixtures/valid.toml` o `fixtures/commented.toml` y escribe un archivo generado en `results/`. Las transcripciones exactas están guardadas como `results/example-*.txt`.

## Qué demuestra el laboratorio

- `fixtures/ownership-trap.toml` parsea sin errores en los tres runtimes, pero `features` termina en `database.server.features` y los valores de fecha/hora dentro de `servers[1]`.
- Las sondas de clave duplicada/string sin cerrar fallan en todas partes, pero `tomlj` devuelve dos errores para `multi-error.toml` mientras `tomllib`, `tomlkit` y `smol-toml` se detienen en uno.
- Python y Java preservan `9007199254740993` exactamente. `smol-toml` lo rechaza en vez de perder precisión de enteros.
- Solo el round-trip de `tomlkit` conserva `# development port`. `tomli-w`, `smol-toml` y Jackson reescriben los datos sin comentarios.
- Las dotted keys terminan en las mismas rutas anidadas en todos los runtimes, y los strings literales conservan las barras invertidas como dato.
- `tomllib`, `tomlkit` y `smol-toml` aceptan la inline table multilínea de TOML 1.1. En el stack Java, `tomlj` acepta la pasada de sintaxis pero Jackson `TomlMapper` rechaza el salto de línea en la capa de data binding.
