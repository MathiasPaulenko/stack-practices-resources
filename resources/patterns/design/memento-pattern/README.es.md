# Patrón Memento — Recursos Companion

Código companion del [Patrón Memento](https://stackpractices.com/es/patterns/memento-pattern/) en StackPractices: una pila de deshacer ejecutable, pruebas de opacidad por lenguaje y un pequeño laboratorio de fallos.

## Archivos

| Archivo | Descripción |
| --- | --- |
| `src/memento_pattern.py` | `TextEditor` originator en Python, `EditorMemento` con versión de esquema, caretaker `History` acotado |
| `src/mementoPattern.js` | Implementación JavaScript con un `WeakMap` de alcance de módulo para que las instantáneas no expongan propiedades de estado |
| `src/MementoDemo.java` | Implementación Java con una interfaz `Snapshot` vacía y una clase memento anidada privada |
| `src/opacity_probe.py` | Muestra que `_` y `__` no crean privacidad real en Python |
| `src/opacity_probe.js` | Compara estado público congelado, estado oculto con `WeakMap` y enforcement sintáctico de campos `#` privados |
| `src/opacity_typescript.ts` | Muestra que `private` de TypeScript todavía puede leerse en runtime cuando se evita el sistema de tipos |
| `src/failure_lab.js` | Reproduce corrupción por copia superficial, ramas redo obsoletas, rechazo de esquema y pérdida de non-state al serializar |
| `probes/CaretakerPeeking.java` | Cuidador Java intencionalmente inválido; `javac` debe rechazarlo |
| `tests/` | Suites de Python `unittest` y Node `node:test` para simetría de restauración, historial acotado, validación de esquema e inserción |
| `outputs/` | Salidas capturadas de pruebas, tests, demo y laboratorio, regeneradas por `run_probes.py` |

## Inicio rápido

```bash
python src/memento_pattern.py
node src/mementoPattern.js
javac src/MementoDemo.java -d out && java -cp out MementoDemo
```

Ejecuta las suites de tests:

```bash
python -m unittest discover -s tests -p 'test_*.py'
node --test tests/memento_pattern.test.js
```

Regenera toda la evidencia:

```bash
python run_probes.py
```

`run_probes.py` escribe archivos nuevos en `outputs/` y resume los códigos de salida en `outputs/probe-summary.json`. La prueba de Java espera que `probes/CaretakerPeeking.java` falle al compilar con código de salida 1; ese fallo es la evidencia de que el tipo privado anidado del memento no es visible para el código del cuidador.

## Requisitos

- Python 3.10+
- Node.js 18+ para la implementación principal; Node.js con type stripping para `src/opacity_typescript.ts` (el runner pasa `--experimental-strip-types`)
- Java 11+ local, o Docker para los comandos Java usados por `run_probes.py` (`eclipse-temurin:21-jdk`)

No se necesitan dependencias de paquetes.
