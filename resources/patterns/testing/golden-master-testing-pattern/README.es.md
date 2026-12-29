# Golden Master Testing — Laboratorio complementario

Evidencia ejecutable del [patrón Golden Master Testing](https://stackpractices.com/es/patterns/golden-master-testing-pattern/) en StackPractices.

Este repositorio no es una demo de calculadora. Es un laboratorio pequeño de caracterización legacy: un informe de facturas con ramas, un corpus fijo de 240 casos, tres implementaciones de oráculo y mutaciones de código fuente que muestran lo que un golden master puede y no puede demostrar.

## Qué mide el laboratorio

- `corpus.json` es reproducible desde la semilla `20261229`: 180 casos aleatorios sembrados más 60 casos frontera dirigidos a ramas de redondeo, validación, límite VIP y umbral de revisión.
- `golden_master.json` guarda stdout completo para esos 240 casos, capturado con metadatos fijos el 2026-12-29.
- El corpus alcanza todas las líneas no excluidas de `refactored_report.py` y 13 de las 14 ramas medidas. La rama no tomada es la sobrescritura explícita de metadatos, no una regla de negocio.
- Con el código sin cambiar pero con `trace_id`/`generated_at` distintos, el oráculo raw cambia el 100% de los casos; los oráculos depurado y de negocio cambian 0%.
- Las mutaciones semánticas son detectadas por los dos oráculos útiles. Las mutaciones de formato y orden cambian el 98,75% de los casos con texto depurado, pero 0% con la proyección de negocio: ese es exactamente el punto ciego que crea un printer canónico.
- `outputs/stratum-detection.json` proyecta las detecciones del oráculo de negocio sobre los estratos de entrada, así la tabla del corpus se contrasta con impactos medidos y no con buenas intenciones.
- `outputs/golden-master-capture-verify.mp4` graba el harness mínimo verbatim capturando tres casos, pasando con el objetivo intacto y fallando contra el objetivo mutado con exit 1.

La matriz medida está en `outputs/mutation-matrix.json` y `outputs/mutation-matrix.md`. Los SVG de oráculos los genera `scripts/render_oracle_chart.py`; los heatmaps por estrato y el JSON de celdas los genera `scripts/render_stratum_heatmap.py`.

## Estructura

| Ruta | Propósito |
| --- | --- |
| `legacy_report.py` | Implementación anterior al refactor, con ramas, conservada como objetivo de caracterización |
| `refactored_report.py` | Implementación más limpia con el mismo comportamiento observado |
| `generate_corpus.py` | Genera o verifica el corpus determinista |
| `corpus.json` | Inputs fijos y metodología de generación |
| `golden_master.py` | Harness de captura/verificación de stdout completo para el CLI de facturas |
| `golden_master.json` | Línea base capturada: input, stdout y SHA-256 de 240 casos |
| `oracle.py` | Modos de comparación raw, texto depurado y proyección de negocio |
| `run_mutation_matrix.py` | Aplica mutaciones pequeñas y localizadas, y mide la sensibilidad de cada oráculo |
| `measure_coverage.py` | Mide el alcance del corpus con coverage.py en modo branch |
| `measure_baseline_size.py` | Compara tamaños de línea base completa, depurada, hash-only y proyección |
| `demonstrate_scrubber.py` | Produce un diff estable que muestra el ruido de metadatos volátiles |
| `examples/golden_master.py` | Harness mínimo con hash en Python, embebido verbatim en el artículo |
| `examples/golden-master.js` | Harness mínimo con hash en JavaScript, embebido verbatim en el artículo |
| `examples/GoldenMaster.java` | Harness mínimo con hash en Java, embebido verbatim en el artículo |
| `scripts/render_oracle_chart.py` | Renderiza los SVG de sensibilidad del oráculo desde la matriz medida |
| `scripts/render_stratum_heatmap.py` | Deriva los datos de detección por estrato y renderiza los heatmaps localizados |
| `scripts/capture-verify-demo.tape` | Guión VHS de la grabación real captura/acierto/fallo en terminal |
| `scripts/render_capture_verify_demo.py` | Prepara la mutación desechable del objetivo, renderiza el vídeo VHS y valida el resultado |
| `tests/` | Suite pytest para corpus, oráculos, mutaciones, ejemplos y evidencia visual |
| `outputs/` | Mediciones, gráficos, evidencia de terminal y salida de tests versionados |

## Reproducir

Requiere Python 3.12+, pytest 8.3+, coverage.py 7+, Node.js 18+ y un JDK 17+. El entorno de medición usó Python 3.15.2, pytest 8.3.5, coverage.py 7.17.3, Node.js 26.13.1 y OpenJDK 21.0.13.1.

```bash
python generate_corpus.py --check
python -m pytest -q tests
python run_mutation_matrix.py
python measure_coverage.py
python measure_baseline_size.py
python demonstrate_scrubber.py
python scripts/render_oracle_chart.py
python scripts/render_stratum_heatmap.py
```

La ejecución de tests ejercita los harness de Python, JavaScript y Java. Compila `examples/GoldenMaster.java` en un directorio temporal dentro de este recurso y lo borra después. Para regenerar también la evidencia de terminal, instala VHS 2+ y ffmpeg, y ejecuta `python scripts/render_capture_verify_demo.py`.

## Recrear la línea base

La línea base ya está commiteada; no hace falta recapturarla. Para demostrar que la ruta de captura es ejecutable:

```bash
python golden_master.py capture \
  --env REPORT_TRACE_ID=baseline-capture-2026-12-29 \
  --env REPORT_GENERATED_AT=2026-12-29T00:00:00+00:00
python golden_master.py verify --oracle business \
  --env REPORT_TRACE_ID=different-verification-run \
  --env REPORT_GENERATED_AT=2026-12-29T04:00:00+00:00
```

El primer comando reescribe `golden_master.json`. El segundo debería pasar aunque los metadatos sean distintos, porque el oráculo de negocio ignora los campos volátiles. Una comparación raw con metadatos distintos debería fallar; ese fallo es justamente lo que demuestra el ejercicio del scrubber.

## Cómo leer los oráculos

- **Igualdad raw** solo sirve cuando controlas todos los bytes de salida. Si no, los metadatos runtime hacen fallar un sistema que no cambió.
- **Igualdad depurada** elimina campos volátiles conocidos, pero sigue tratando cada byte restante como contrato.
- **Proyección de negocio** convierte el informe en valores canónicos. Sobrevive a reordenamientos y ruido de formato numérico, pero no puede detectar esos cambios. Úsala solo cuando esos bytes no forman parte del contrato.

Ese trade-off es la razón por la que un golden master es una herramienta de caracterización, no una prueba de corrección.
