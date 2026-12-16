# Patrón Memento — Recursos Companion

Código companion del [Patrón Memento](https://stackpractices.com/es/patterns/memento-pattern/) en StackPractices: una pila de deshacer ejecutable, pruebas de opacidad por lenguaje, un pequeño laboratorio de fallos y extras aplicados solo en TypeScript.

## Archivos

`extras/` contiene los ejemplos aplicados solo en TypeScript que se mantienen fuera del cuerpo del artículo por densidad; aquí sí compilan y tienen tests.

| Archivo | Descripción |
| --- | --- |
| `src/memento_pattern.py` | `TextEditor` originator en Python, `EditorMemento` con versión de esquema, caretaker `History` acotado |
| `src/mementoPattern.js` | Implementación JavaScript con un `WeakMap` de alcance de módulo para que las instantáneas no expongan propiedades de estado |
| `src/MementoDemo.java` | Implementación Java con una interfaz `Snapshot` vacía y una clase memento anidada privada |
| `src/undo_redo_history.py` | Cuidador undo/redo de Python que limpia el futuro redo cuando un checkpoint crea una rama |
| `src/undo_redo_history.js` | Cuidador undo/redo de JavaScript extraído del laboratorio de fallos y cubierto por tests |
| `src/UndoRedoHistory.java` | Cuidador undo/redo de Java que usa solo la interfaz vacía `Snapshot` |
| `extras/memento_state_typescript.mts` | Extras de snapshots de estado en TypeScript: undo/redo tipado de editor, checkpoints de juego y wizard multi-paso acotado |
| `extras/memento_state_typescript_demo.mts` | Demo ejecutable de los extras TypeScript con type stripping de Node |
| `src/opacity_probe.py` | Muestra que `_` y `__` no crean privacidad real en Python |
| `src/opacity_probe.js` | Compara estado público congelado, estado oculto con `WeakMap` y enforcement sintáctico de campos `#` privados |
| `src/opacity_typescript.ts` | Muestra que `private` de TypeScript todavía puede leerse en runtime cuando se evita el sistema de tipos |
| `src/failure_lab.js` | Reproduce corrupción por copia superficial, ramas redo obsoletas, rechazo de esquema y pérdida de non-state al serializar |
| `probes/CaretakerPeeking.java` | Cuidador Java intencionalmente inválido; `javac` debe rechazarlo |
| `tests/` | Tests de Python `unittest` y Node `node:test`, una suite TypeScript de `node:test`, más una clase Java con `main`, para simetría de restauración, historial acotado, validación de esquema, inserción, invalidación de redo y aislamiento de copias |
| `outputs/` | Salidas capturadas de pruebas, tests, demo, typecheck y laboratorio, regeneradas por `run_probes.py` |
| `package.json`, `tsconfig.json` | Toolchain estricto de TypeScript para los extras; sin dependencias de paquetes en runtime |
| `scripts/build_redo_visual.py` | Regenera los diagramas localizados de la rama redo en `results/charts/` |
| `scripts/build_memory_model.cjs` | Mide payloads JSON representativos, escribe los datos CSV/JSON del modelo de memoria y regenera los gráficos localizados del trade-off |
| `scripts/memento-evidence-terminal.tape` | Tape de VHS de la captura terminal histórica conservada en `results/captures/` |
| `results/` | Evidencia visual y tabular generada que usa el artículo: diagramas redo, gráficos del trade-off de memoria y datos del modelo |

## Inicio rápido

```bash
python src/memento_pattern.py
node src/mementoPattern.js
javac src/MementoDemo.java -d out && java -cp out MementoDemo
```

Ejecuta las suites de tests:

```bash
python -m unittest discover -s tests -p 'test_*.py'
node --test tests/memento_pattern.test.js tests/undo_redo_history.test.js
javac -d out src/MementoDemo.java src/UndoRedoHistory.java tests/UndoRedoHistoryTest.java && java -cp out UndoRedoHistoryTest
npm install
npm run typecheck
npm run test:typescript
```

Regenera toda la evidencia:

```bash
python run_probes.py
```

`run_probes.py` escribe archivos nuevos en `outputs/` y resume los códigos de salida en `outputs/probe-summary.json`. La prueba de Java espera que `probes/CaretakerPeeking.java` falle al compilar con código de salida 1; ese fallo es la evidencia de que el tipo privado anidado del memento no es visible para el código del cuidador.

Regenera los assets visuales de evidencia:

```bash
python scripts/build_redo_visual.py
node scripts/build_memory_model.cjs
```

`build_memory_model.cjs` reescribe `results/data/memento-memory-model.csv`, `results/data/memento-memory-model.json` y los cuatro gráficos localizados `memento-memory-tradeoff*.svg`. La captura terminal histórica puede regenerarse aparte con `vhs scripts/memento-evidence-terminal.tape`; su poster es un frame extraído del MP4 con ffmpeg.

## Requisitos

- Python 3.10+
- Node.js 18+ para la implementación principal; Node.js 22.18+ con type stripping para `src/opacity_typescript.ts` y los extras TypeScript (el runner pasa `--experimental-strip-types`)
- Java 11+ local, o Docker para los comandos Java usados por `run_probes.py` (`eclipse-temurin:21-jdk`)
- Opcional para regenerar la captura de terminal: VHS y ffmpeg

El material de Python, JavaScript y Java no necesita dependencias de paquetes. Los extras TypeScript usan `typescript` y `@types/node` solo como dependencias de desarrollo instaladas con `npm install`; la ejecución en runtime sigue usando type stripping de Node.
