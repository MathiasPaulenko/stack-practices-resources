# Funciones Debounce y Throttle en JavaScript

Recurso companion para [StackPractices](https://stackpractices.com/es/recipes/javascript-debounce-throttle-implementation/).

## Contenidos

- `src/debounce.js` — debounce con leading/trailing edge, `cancel()`, `flush()` y preservación del receptor
- `src/throttle.js` — throttle con leading/trailing edge, `cancel()`, `flush()` y preservación del receptor
- `src/latest-only-query.js` — protección que aborta trabajo superado y evita que respuestas async viejas sobrescriban estado más nuevo
- `src/debounce-advanced.js`, `src/debounce-cancelable.js`, `src/throttle-trailing.js` — wrappers de compatibilidad sobre las implementaciones probadas
- `src/autosave.js` — autoguardado práctico con debounce
- `src/scroll-progress.js` — progreso de scroll práctico con throttle
- `src/use-debounce.js` — custom hook de React para debounce
- `examples/search-autocomplete.js` — factory de autocomplete con debounce y protección contra respuestas viejas
- `examples/autosave-usage.js` — ejemplo ejecutable de flush/cancel
- `examples/race-visual.js` — demo de terminal pausada de la carrera de respuestas stale, usada para el clip grabado en la receta
- `test/behavior-matrix.js` — matriz semántica determinista con mock timers de Node
- `test/async-ordering.js` — simulación determinista de respuestas async fuera de orden
- `test/browser-event-lab.py` — mediciones de conteo de eventos de input, tipo scroll y resize en Chromium, Firefox y WebKit con Playwright
- `evidence/` — salidas versionadas producidas por los harnesses de test
- `extras/event-burst-simulation/` — simulaciones en Python, JavaScript y Java que alimentan la misma ráfaga de eventos a debounce y throttle

## Verificación

Ejecuta las comprobaciones deterministas desde este directorio:

```bash
node test/behavior-matrix.js
node test/async-ordering.js
node test/search-autocomplete-example.js
node examples/autosave-usage.js
```

Ejecuta el laboratorio de navegador cuando Playwright para Python esté disponible:

```bash
python test/browser-event-lab.py
```

Cada comando sale con código distinto de cero cuando falla una aserción y reescribe el JSON correspondiente en `evidence/`. El laboratorio usa flujos de eventos sintéticos en navegadores headless. Su valor es comparativo — conteo de callbacks y trabajo del handler bajo el mismo flujo — no reemplaza datos INP de campo. La celda de resize muta un elemento real para `ResizeObserver` mientras despacha eventos resize sintéticos marcados para las estrategias de listener; mide batching y conteo de callbacks, no un arrastre humano de ventana.

Las simulaciones multilenguaje anteriores siguen disponibles:

```bash
python extras/event-burst-simulation/src/debounce_throttle_simulation.py
node extras/event-burst-simulation/src/debounce-throttle-simulation.js
```

## Requisitos

- Node.js 20+ para la matriz de comportamiento con mock timers
- Python 3.10+ y Playwright para Python para el laboratorio de navegador
- Un JDK para la simulación de ráfagas en Java
- React 18+ para el hook `useDebounce`
