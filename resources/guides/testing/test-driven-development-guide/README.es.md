# Desarrollo Guiado por Pruebas — Companion

Evidencia ejecutable de la [guía de Desarrollo Guiado por Pruebas](https://stackpractices.com/es/guides/test-driven-development-guide/) en StackPractices.

El artefacto es una calculadora pequeña de pricing de pedidos con descuentos porcentuales, tope de descuento, redondeo en centavos enteros, validación e impuestos calculados después del descuento. El mismo comportamiento final está implementado en Python, JavaScript y Java. El directorio Python también contiene diez snapshots reproducibles de TDD: cada ciclo combina el siguiente test fallando con la implementación mínima que deja la suite en verde.

## Estructura

| Ruta | Qué contiene |
|---|---|
| `python/` | Implementación y suite final con pytest. |
| `node/` | Implementación y suite final con Vitest, más la configuración de mutation testing con Stryker. |
| `java/` | Implementación final con JUnit 6 y proyecto Maven. |
| `cycles/python/` | Diez snapshots acumulativos de tests y sus implementaciones green. El red del ciclo `n` se reproduce con la implementación green del ciclo `n-1`. |
| `data/test-list.md` | La test list inicial y las entradas añadidas cuando aparecieron casos límite. |
| `data/cycle-log.json` | Metadatos estables de los diez ciclos reproducidos. |
| `data/mutation-summary.json` | Resumen estable de la corrida de Stryker: 42 mutantes eliminados, 2 supervivientes y un mutation score de 95,45. |
| `data/feedback-times.json` | Medición con hyperfine de los tres comandos locales de test. |
| `evidence/` | Salida normalizada de pytest capturada para cada red y green reproducido. |
| `results/` | SVG generados para los gráficos de feedback y mutation testing, además de la captura de terminal de la reproducción. |
| `scripts/` | Scripts que reproducen ciclos, resumen los resultados de mutation testing, miden feedback, generan los gráficos y regeneran la captura de terminal. |

## Ejecutar las suites finales

Requisitos: Python 3.10+, Node.js 20+, JDK 17+ y Maven 3.9+ para la suite Java.

```bash
# Python: 11 casos de test
cd python
pip install -r requirements.txt
python -m pytest -q

# JavaScript: 11 casos de test
cd ../node
npm install
npm test

# Java: 10 métodos de test; un método cubre los dos casos de entrada negativa
cd ../java
mvn -q test
```

## Reproducir la secuencia red-green

```bash
python scripts/replay_tdd_cycles.py
```

Resultado esperado:

```text
10 cycles replayed: every red failed and every green passed
```

El script copia cada snapshot en un directorio temporal, ejecuta pytest primero contra la implementación green anterior, guarda la salida red en `evidence/cycle-XX-red.txt`, copia después la implementación green del ciclo y guarda `evidence/cycle-XX-green.txt`. También verifica que la implementación y la suite final de Python sean idénticas byte a byte a los snapshots del ciclo 10.

Estos snapshots son evidencia reproducible de la secuencia de diseño. No son mediciones del tiempo humano de codificación, y la guía no los trata como tales.

## Regenerar la evidencia visual

```bash
python scripts/visual_replay.py --pace 0
python scripts/render_mutation_chart.py
vhs scripts/tdd-cycle-replay.tape
ffmpeg -y -sseof -0.2 -i results/captures/tdd-cycle-replay.mp4 -frames:v 1 -update 1 results/captures/tdd-cycle-replay-poster.webp
```

`visual_replay.py` es una vista compacta de terminal sobre los mismos snapshots que usa `replay_tdd_cycles.py`: sigue ejecutando pytest para cada estado red y green, pero imprime una fila por ciclo en lugar de la salida completa de los tests. El estado red aparece primero y el resultado green completa esa misma fila. El tape de VHS ejecuta ese script de verdad; no teclea una transcripción prefabricada. En Windows, ejecuta VHS desde Git Bash para que `Set Shell "bash"` no resuelva contra el launcher de WSL. El MP4 versionado es la captura resultante, y el poster WebP se extrae de su frame final.

## Mutation testing

```bash
cd node
npm install
npm run mutate
cd ..
python scripts/summarize_mutation.py
```

La ejecución medida instrumentó 44 mutantes en `node/orderPricing.js`: 42 fueron eliminados y 2 sobrevivieron, con un mutation score de 95,45. Los dos supervivientes cambian `< 0` por `<= 0` en la validación de entrada. Sobrevivieron porque la test list nunca especifica si una línea con precio cero o cantidad cero es válida. Esa es la lección útil: mutation testing expone decisiones de negocio que faltan; no las decide por ti.

`npm run mutate` escribe el informe detallado y volátil en `data/stryker-report.json`. La evidencia versionada es el resumen estable de `data/mutation-summary.json`.

## Medir el tiempo de feedback

```bash
python scripts/measure_feedback.py
python scripts/render_feedback_chart.py
```

Si Maven no está en `PATH`, define primero `MAVEN_CMD` apuntando al ejecutable (`mvn.cmd` en Windows). La medición de pytest desactiva la autocarga de plugins con `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` para que los plugins instalados globalmente no formen parte del tiempo de feedback del artefacto. La medición versionada usó hyperfine 2.0.0, 3 ejecuciones de calentamiento y 15 ejecuciones medidas por suite en Windows 11 con un AMD Ryzen 9 9950X3D:

| Suite | Media wall-clock |
|---|---:|
| Python/pytest | 0,391 s |
| JavaScript/Vitest | 0,356 s |
| Java/JUnit vía Maven | 2,340 s |

Los comandos incluyen el arranque del proceso y de la herramienta de build. Deben leerse como evidencia del bucle de feedback de este artefacto pequeño en una máquina, no como una comparativa de lenguajes.

Guía original: https://stackpractices.com/es/guides/test-driven-development-guide/
