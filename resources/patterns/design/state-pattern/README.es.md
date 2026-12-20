# Patrón State — Companion

Código de acompañamiento de la página del [Patrón State](https://stackpractices.com/es/patterns/state-pattern/).

## Resumen

Este companion convierte el ciclo de vida del pedido en un artefacto verificable en lugar de un ejemplo basado solo en diagramas:

- Implementaciones GoF con clases de estado en Python, JavaScript y Java
- Implementaciones dirigidas por tabla del mismo ciclo de vida en los tres lenguajes
- Política estricta de `InvalidTransition` para eventos ilegales
- Harnesses de matriz que cubren los 12 pares estado/evento
- Suites pequeñas de tests, solo con stdlib, para estados terminales y transiciones inválidas
- Salidas de evidencia versionadas en `evidence/`

El ciclo de vida es `pending -> paid -> shipped`, con `cancelled` alcanzable desde `pending` y `paid`. Tanto `shipped` como `cancelled` son terminales en este modelo.

## Estructura

```text
verify.py                         # ejecuta demos, tests, harnesses de matriz y comprobaciones de evidencia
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
matrix: 12/12 rows identical across Python, JavaScript, Java
tests: Python unittest, node:test, and Java assertions passed
evidence: generated outputs match evidence/*.txt
```

El verificador compila las fuentes Java en un directorio temporal, ejecuta todas las demos y harnesses, compara las salidas de los tres lenguajes y las comprueba contra los archivos versionados en `evidence/`.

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
cd java && javac StatePatternDemo.java TransitionMatrix.java && java TransitionMatrix
```

Cada comando imprime las mismas 12 filas más la cabecera. Los informes generados están guardados como `evidence/transition-matrix-python.txt`, `evidence/transition-matrix-javascript.txt` y `evidence/transition-matrix-java.txt`.

## Relacionado

- [Patrón State en StackPractices](https://stackpractices.com/es/patterns/state-pattern/) — explicación completa, política de transiciones, compromisos de propiedad y notas de testing
