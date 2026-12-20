# Patrón State — Companion

Código de acompañamiento de la página del [Patrón State](https://stackpractices.com/es/patterns/state-pattern/).

## Resumen

Este companion convierte el ciclo de vida del pedido en un artefacto verificable en lugar de un ejemplo basado solo en diagramas:

- Implementaciones GoF con clases de estado en Python, JavaScript y Java
- Implementaciones dirigidas por tabla del mismo ciclo de vida en los tres lenguajes
- Política estricta de `InvalidTransition` para eventos ilegales
- Harnesses de matriz que cubren los 12 pares estado/evento en ambos estilos de implementación y miden `state_after` junto a los efectos capturados
- Gráficos SVG localizados para escritorio/móvil generados desde la evidencia de la matriz
- Suites pequeñas de tests, solo con stdlib, para estados terminales y transiciones inválidas
- Salidas de evidencia versionadas en `evidence/`

El ciclo de vida es `pending -> paid -> shipped`, con `cancelled` alcanzable desde `pending` y `paid`. Tanto `shipped` como `cancelled` son terminales en este modelo.

## Estructura

```text
verify.py                         # ejecuta demos, tests, harnesses de matriz, comprobaciones de evidencia y generación de gráficos
make_matrix_chart.py              # renderiza SVG localizados de escritorio/móvil desde la evidencia de la matriz
python/
├── state_pattern.py              # implementación GoF con transiciones controladas por estado
├── table_driven.py               # implementación dirigida por tabla del mismo ciclo de vida
├── transition_matrix.py          # imprime el resultado de cada estado/evento
└── test_state_pattern.py         # suite unittest
javascript/
├── state_pattern.js              # implementación GoF con transiciones controladas por estado
├── table_driven.js               # implementación dirigida por tabla del mismo ciclo de vida
├── transition_matrix.js          # imprime el resultado de cada estado/evento
└── test_state_pattern.js         # suite node:test
java/
├── StatePatternDemo.java         # implementación GoF, demo autocontenida
├── TableDrivenDemo.java          # implementación dirigida por tabla del mismo ciclo de vida
├── TransitionMatrix.java         # imprime el resultado de cada estado/evento
└── StatePatternTest.java         # harness de aserciones
evidence/
├── demo-*.txt                    # salida de demo de ambos estilos de implementación
├── transition-matrix-*.txt       # informes generados de 12 filas
├── charts/                       # SVG localizados de escritorio/móvil generados desde la matriz
└── verify.txt                    # resumen de verificación
```

## Requisitos

- Python 3.9+ (sin dependencias)
- Node.js 18+ (sin dependencias)
- JDK 17+

## Verificar todo

```bash
python verify.py
```

Salida esperada:

```text
demos: same text across Python, JavaScript, Java
table-driven demos: same behavior as class implementations
matrix: 12/12 rows identical across Python, JavaScript, Java (4 accepted, 8 rejected unchanged)
table matrix: 12/12 rows identical to class implementations in Python, JavaScript, Java
tests: Python unittest, node:test, and Java assertions passed
evidence: generated outputs match evidence/*.txt
charts: localized desktop/mobile SVGs regenerated from matrix evidence
```

El verificador compila las fuentes Java en un directorio temporal, ejecuta todas las demos y harnesses, compara las salidas de los tres lenguajes, contrasta la matriz completa de clases con la matriz completa dirigida por tabla en cada lenguaje, y comprueba los informes de clases contra los archivos versionados en `evidence/`.

## Ejecutar demos individuales

```bash
python python/state_pattern.py
node javascript/state_pattern.js
cd java && javac StatePatternDemo.java && java StatePatternDemo
```

Salida esperada:

```text
Processing payment...
Shipping order...
Rejected: cancel not allowed in shipped
```

Variantes dirigidas por tabla:

```bash
python python/table_driven.py
node javascript/table_driven.js
cd java && javac StatePatternDemo.java TableDrivenDemo.java && java TableDrivenDemo
```

## Ejecutar los tests

```bash
python -m unittest discover -s python -p "test_*.py"
node --test javascript/test_state_pattern.js
cd java && javac StatePatternDemo.java StatePatternTest.java && java StatePatternTest
```

Cada suite verifica el camino feliz, el rechazo de enviar antes de pagar, los pedidos enviados no cancelables y `cancelled` como estado terminal.

## Generar la matriz de transiciones

```bash
python python/transition_matrix.py
node javascript/transition_matrix.js
cd java && javac StatePatternDemo.java TableDrivenDemo.java TransitionMatrix.java && java TransitionMatrix
```

Pasa `table` como argumento final para sondear la implementación dirigida por tabla:

```bash
python python/transition_matrix.py table
node javascript/transition_matrix.js table
cd java && javac StatePatternDemo.java TableDrivenDemo.java TransitionMatrix.java && java TransitionMatrix table
```

Cada comando imprime las mismas 12 filas más la cabecera. Cada fila registra el resultado del evento, el `state_after` medido y cualquier efecto capturado. Los informes generados de la implementación de clases están guardados como `evidence/transition-matrix-python.txt`, `evidence/transition-matrix-javascript.txt` y `evidence/transition-matrix-java.txt`; el informe dirigido por tabla debe coincidir exactamente con ellos.

`python make_matrix_chart.py` convierte esa matriz verificada en SVG localizados de escritorio y móvil dentro de `evidence/charts/`. Son evidencia visual determinista, no diagramas editados a mano.

## Relacionado

- [Patrón State en StackPractices](https://stackpractices.com/es/patterns/state-pattern/) — explicación completa, política de transiciones, compromisos de propiedad y notas de testing
