# Analizar argumentos de línea de comandos — recursos companion

Laboratorio companion de la [receta Parse Command Line Arguments](https://stackpractices.com/es/recipes/parse-command-line-arguments/) en StackPractices.

El laboratorio implementa tres veces la misma CLI pequeña `filex`: con `argparse` en Python, Commander en Node.js y picocli en Java. Cada implementación soporta subcomandos, opciones tipadas, flags booleanos, stdin/stdout mediante `-`, códigos de salida para reglas de negocio y `--` para nombres de archivo que empiezan por guion.

## Estructura

| Ruta | Descripción |
|---|---|
| `examples/quickstart_argparse.py` | Ejemplo mínimo de argparse embebido en la receta |
| `examples/quickstart_commander.js` | Ejemplo mínimo de Commander embebido en la receta |
| `java-src/FilexQuickstart.java` | Ejemplo mínimo de picocli embebido en la receta |
| `examples/filex_argparse.py` | Implementación con argparse de Python |
| `examples/filex_commander.js` | Implementación con Commander de Node.js |
| `java-src/FilexCli.java` | Implementación con picocli de Java |
| `examples/config_probe_argparse.py` | Sonda de precedencia de configuración en Python |
| `examples/config_probe_commander.js` | Sonda de precedencia de configuración con Commander |
| `java-src/ConfigProbe.java` | Sonda de precedencia de configuración con picocli |
| `fixtures/` | Entradas compartidas, incluido un nombre de archivo que empieza por `--` |
| `scripts/run_experiment.py` | Ejecuta 14 casos de comportamiento y cuatro escenarios de precedencia en los tres runtimes |
| `scripts/build_matrix.py` | Deriva la matriz de comportamiento de las ejecuciones medidas |
| `scripts/build_config_precedence.py` | Deriva el dataset de precedencia y los SVG de las ejecuciones medidas |
| `scripts/test-evidence.py` | Oráculos de salidas, códigos de salida, stderr y snapshots de ayuda |
| `scripts/test-quickstarts.py` | Smoke tests de los quickstarts embebidos en la receta |
| `snapshots/` | Salida dorada de ayuda para cada runtime |
| `results/` | Transcripciones capturadas, `runs.json`, `matrix.json` y artefactos de precedencia |

## Reproducir

Requisitos: Python 3.11+, Node.js 20+, JDK 21 y Maven 3.9+ o Docker. El runner usa Maven local si está disponible y recurre a la imagen Docker `maven:3.9.11-eclipse-temurin-21` si no lo está.

```bash
python scripts/run_experiment.py
python scripts/build_matrix.py
python scripts/build_config_precedence.py
python scripts/test-evidence.py
python scripts/test-quickstarts.py
```

La corrida verificada contiene 54 ejecuciones de proceso: 42 de comportamiento CLI (14 casos × 3 runtimes) más 12 sondas de precedencia de configuración (4 escenarios × 3 runtimes). `test-evidence.py` comprueba los bytes del happy path, stdin/stdout, códigos de salida de errores de uso, separación de stderr, manejo de `--`, archivos ausentes, validación estricta, snapshots exactos de ayuda y resolución de precedencia consistente entre runtimes.

## Ejemplos manuales

```bash
python examples/filex_argparse.py convert fixtures/sample.txt --output - --count 2 --uppercase --verbose
node examples/filex_commander.js validate fixtures/sample.txt --strict
java -cp 'target/classes;target/dependency/picocli-4.7.6.jar' FilexCli convert fixtures/sample.txt --output -
```

En Linux o macOS, usa `:` en lugar de `;` en el classpath de Java.
