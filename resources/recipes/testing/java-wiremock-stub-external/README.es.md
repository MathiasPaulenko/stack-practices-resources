# Harness de APIs externas con WireMock 3.x

Proyecto companion de la receta de StackPractices sobre stubs de APIs HTTP externas con WireMock en Java.

El proyecto tiene tres capas:

1. `QuickstartWireMockTest`: el test completo de JUnit 5 con extensión programática copiado verbatim en la receta.
2. `DeclarativeWireMockTest`: un test mínimo con `@WireMockTest(httpPort = 0)` que verifica la inyección de `WireMockRuntimeInfo`.
3. `WireMockBehaviorTest`: un harness de trece escenarios que verifica stubs solapados, prioridad explícita, matching de path/query, manejo de HTTP 500 y 429, timeouts del cliente, resets de conexión, JSON malformed en respuestas de éxito, retry stateful, response templating, fixtures con body file, reset de la extensión y el informe near-miss de una request sin coincidencia.

## Requisitos

- Java 11 o superior. El proyecto compila con `maven.compiler.release=11`; la corrida registrada usó Java 21.0.13.1.
- Python 3.10 o superior para `run_evidence.py`.
- No hace falta instalar Maven aparte; usa el Maven Wrapper incluido.

## Ejecutar los tests

```bash
./mvnw test
```

En Windows, ejecuta `.\mvnw.cmd test` si la shell no ejecuta `./mvnw` directamente.

Regenera la evidencia destilada con:

```bash
python run_evidence.py
```

Resumen registrado:

```text
Tests run: 15, Failures: 0, Errors: 0, Skipped: 0
example.DeclarativeWireMockTest: tests=1, failures=0, errors=0, skipped=0
example.QuickstartWireMockTest: tests=1, failures=0, errors=0, skipped=0
example.WireMockBehaviorTest: tests=13, failures=0, errors=0, skipped=0
```

## Salidas de evidencia

- `results/failure-matrix.json`: matriz machine-readable con estímulo, comportamiento observado y assertion de los trece escenarios de WireMock.
- `results/evidence/mvn-test.txt`: resumen destilado de la corrida de tests.
- `results/evidence/near-miss.txt`: informe exacto que devuelve WireMock cuando el header `Authorization` no coincide.
- `results/evidence/stateful-sequence.txt`: secuencia verificada de retry 503 → 201.
- `results/evidence/templating-proof.txt`: dos respuestas reales generadas por templating para IDs de pago distintos.
- `results/timeout-margin.csv` y `results/timeout-margin-summary.json`: tiempos medidos de 25 timeouts de cliente contra un stub demorado 1200 ms, registrados por `TimeoutMarginProbe`.
- `results/wiremock-timeout-margin*.svg`: visualización localizada desktop/móvil del dataset de margen de timeout, renderizada por `scripts/render_timeout_margin_svg.py`.

`failure-matrix.json` registra el runtime de Java usado por el harness; la fila de timeout del test registra el orden estable en vez de una medición ruidosa en milisegundos. Los milisegundos se miden aparte con la sonda, que es un harness de medición, no una aserción de test.

## Estructura

- `pom.xml`: WireMock 3.13.3, Jackson Databind 2.23.1, JUnit Jupiter 5.12.2, Surefire 3.5.3, Java release 11.
- `src/main/java/example/PaymentClient.java`: cliente HTTP pequeño usado para ejercitar estados, parsing de JSON, timeout, retry y fallos de red.
- `src/test/java/example/QuickstartWireMockTest.java`: quickstart copiable mostrado en la receta.
- `src/test/java/example/DeclarativeWireMockTest.java`: variante declarativa con `@WireMockTest` e inyección de `WireMockRuntimeInfo`.
- `src/test/java/example/WireMockBehaviorTest.java`: harness de comportamiento y escritor de evidencia.
- `src/test/java/example/TimeoutMarginProbe.java`: sonda de medición independiente (no es un test; no altera el conteo en verde) ejecutada por `run_evidence.py` tras la suite.
- `src/test/resources/__files/payment-created.json`: fixture de respuesta servido mediante `withBodyFile`.
- `run_evidence.py`: runner de tests y validación/destilación de evidencia.

`target/` es salida de build. La evidencia pensada para lectores vive en `results/`.
