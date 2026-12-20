# Harness de APIs externas con WireMock 3.x

Proyecto companion de la receta de StackPractices sobre stubs de APIs HTTP externas con WireMock en Java.

El proyecto tiene dos capas:

1. `QuickstartWireMockTest`: el test completo de JUnit 5 copiado verbatim en la receta.
2. `WireMockBehaviorTest`: un harness de once escenarios que verifica stubs solapados, prioridad explícita, matching de path/query, manejo de HTTP 500 y 429, timeouts del cliente, resets de conexión, retry stateful, response templating, reset de la extensión y el informe near-miss de una request no matcheada.

## Requisitos

- Java 11 o superior. El proyecto compila con `maven.compiler.release=11`; la corrida registrada usó Java 21.0.13.1.
- Python 3.10 o superior para `run_evidence.py`.
- No hace falta instalar Maven aparte; usa el Maven Wrapper incluido.

## Ejecutar los tests

```bash
./mvnw test
```

En Windows, ejecuta `mvnw.cmd test` si la shell no ejecuta `./mvnw` directamente.

Regenera la evidencia destilada con:

```bash
python run_evidence.py
```

Resumen registrado:

```text
Tests run: 12, Failures: 0, Errors: 0, Skipped: 0
example.QuickstartWireMockTest: tests=1, failures=0, errors=0, skipped=0
example.WireMockBehaviorTest: tests=11, failures=0, errors=0, skipped=0
```

## Salidas de evidencia

- `results/failure-matrix.json`: matriz machine-readable con estímulo, comportamiento observado y assertion de los once escenarios de WireMock.
- `results/evidence/mvn-test.txt`: resumen destilado de la corrida de tests.
- `results/evidence/near-miss.txt`: informe exacto que devuelve WireMock cuando el header `Authorization` no matchea.
- `results/evidence/stateful-sequence.txt`: secuencia verificada de retry 503 → 201.
- `results/evidence/templating-proof.txt`: dos respuestas reales generadas por templating para IDs de pago distintos.

Los archivos de evidencia no incluyen timestamp de generación. `failure-matrix.json` registra el runtime de Java usado por el harness; el tiempo transcurrido de la fila de timeout es una medición y puede variar ligeramente entre corridas.

## Estructura

- `pom.xml`: WireMock 3.13.2, JUnit Jupiter 5.12.2, Surefire 3.5.3, Java release 11.
- `src/main/java/example/PaymentClient.java`: cliente HTTP pequeño usado para ejercitar estados, timeout, retry y fallos de red.
- `src/test/java/example/QuickstartWireMockTest.java`: quickstart copiable mostrado en la receta.
- `src/test/java/example/WireMockBehaviorTest.java`: harness de comportamiento y escritor de evidencia.
- `run_evidence.py`: runner de tests y validación/destilación de evidencia.

`target/` es salida de build. La evidencia pensada para lectores vive en `results/`.
