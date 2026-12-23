# Concurrencia Java en Producción — Laboratorio complementario

Companion reproducible de la guía de StackPractices
[Concurrencia Java en producción: decisiones medidas](https://stackpractices.com/es/guides/complete-guide-java-concurrency/).

No es una colección suelta de snippets. Es el laboratorio detrás de los números citados en la guía: un harness Java sin dependencias, los CSV brutos, la metodología de medición, el generador de gráficos y ejemplos ejecutables cuya salida está verificada.

## Contenido

| Ruta | Propósito |
| --- | --- |
| `src/ConcurrencyLab.java` + clases de experimentos | Laboratorio medido para I/O limitada por downstream, pinning, backpressure, contención, timeouts, cancelación y evidencia de deadlock |
| `examples/BoundedExecutorExample.java` | Ejemplo de executor acotado, byte a byte igual al incluido en la guía |
| `examples/LockOrderingExample.java` | Ejemplo de transferencia con orden de locks estable |
| `examples/TimeoutCancellationExample.java` | Demuestra que `CompletableFuture.orTimeout` no detiene al worker, y cómo sí lo hace un token de cancelación |
| `tests/ConcurrencyTest.java` | Comprobaciones de invariantes sin dependencias; no afirman timing |
| `scripts/run_experiments.py` | Compila una vez con JDK 21 y ejecuta el mismo bytecode en JDK 21 y JDK 25 |
| `scripts/render_charts.py` | Regenera los SVG desde los CSV canónicos |
| `scripts/verify_examples.py` | Compila y ejecuta los ejemplos y las comprobaciones de invariantes |
| `artifacts/` | CSV/texto canónicos, `methodology.json` y gráficos generados |

## Requisitos

- JDK 21. Define `JDK21_HOME` si no es el primer `java`/`javac` del `PATH`.
- JDK 25 para la comparación medida. Define `JDK25_HOME` o pasa `--jdk25-home`.
- Python 3.10+ para los scripts. No hacen falta paquetes externos de Python ni de Java.

El laboratorio usa `javac` plano en vez de Maven o Gradle por una razón práctica: no tiene dependencias externas y el experimento de pinning necesita ejecutar exactamente el mismo bytecode en dos runtimes distintos.

## Verificar los ejemplos

```bash
python scripts/verify_examples.py
```

Salida esperada:

```text
examples verified
```

## Reproducir los artefactos medidos

```bash
python scripts/run_experiments.py --jdk25-home /path/to/jdk-25 --output-dir artifacts/local
python scripts/render_charts.py --artifacts-dir artifacts/local --output-dir artifacts/local/charts
```

Eso escribe un nuevo conjunto de mediciones en `artifacts/local` y deja intactos los archivos canónicos de `artifacts/`. El script se niega a sobrescribir un conjunto de mediciones existente salvo que se pase `--force`. Es intencionado: la guía cita una corrida concreta de medición. Reemplaza los artefactos canónicos solo cuando publiques intencionadamente una nueva corrida, y actualiza con ella la prosa de la guía y los gráficos.

El harness compila `src/*.java` una vez con el compilador de JDK 21 y después ejecuta:

- pinning en JDK 21 y JDK 25
- escenarios de I/O en JDK 25
- backpressure, contención, timeout, cancelación y deadlock en JDK 25

Consulta `artifacts/methodology.json` para ver máquina, sistema operativo, versiones exactas de JDK, parámetros y caveats.

## Regenerar los gráficos

```bash
python scripts/render_charts.py
```

El script escribe los SVG de escritorio y móvil, en inglés y español, dentro de `artifacts/charts/`. Lee la fecha de medición desde `artifacts/methodology.json`; el generador no tiene ninguna fecha hardcodeada.

## Ejemplos adicionales de referencia

`src/ExecutorExamples.java` es una colección ejecutable de formas pequeñas de executors. `src/CircuitBreaker.java` es una implementación didáctica compacta con ownership explícito del executor y una sola sonda half-open; en producción suele ser mejor usar una librería de resiliencia mantenida.
