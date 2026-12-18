# Debounce and Throttle Functions in JavaScript

Companion resource for [StackPractices](https://stackpractices.com/recipes/javascript-debounce-throttle-implementation/).

## Contents

- `src/debounce.js` — debounce with leading/trailing edge, `cancel()`, `flush()`, and receiver forwarding
- `src/throttle.js` — throttle with leading/trailing edge, `cancel()`, `flush()`, and receiver forwarding
- `src/latest-only-query.js` — guard that aborts superseded work and prevents stale async responses from overwriting newer state
- `src/debounce-advanced.js`, `src/debounce-cancelable.js`, `src/throttle-trailing.js` — compatibility wrappers around the tested implementations
- `src/autosave.js` — practical autosave with debounce
- `src/scroll-progress.js` — practical scroll progress with throttle
- `src/use-debounce.js` — React custom hook for debounce
- `examples/search-autocomplete.js` — autocomplete factory with debounce plus stale-response protection
- `examples/autosave-usage.js` — executable flush/cancel example
- `examples/race-visual.js` — paced terminal demo of the stale-response race, used for the recorded clip on the recipe page
- `test/behavior-matrix.js` — deterministic semantic matrix using Node mock timers
- `test/async-ordering.js` — deterministic out-of-order async response simulation
- `test/browser-event-lab.py` — Chromium, Firefox, and WebKit input, scroll-like, and resize event-count measurements with Playwright
- `evidence/` — versioned outputs produced by the test harnesses
- `extras/event-burst-simulation/` — Python, JavaScript, and Java simulations that feed the same burst of events into debounce and throttle

## Verification

Run the deterministic checks from this directory:

```bash
node test/behavior-matrix.js
node test/async-ordering.js
node test/search-autocomplete-example.js
node examples/autosave-usage.js
```

Run the browser lab when Playwright for Python is available:

```bash
python test/browser-event-lab.py
```

Each command exits nonzero when its assertions fail and rewrites the matching JSON file in `evidence/`. The browser lab uses synthetic event streams in headless browsers. Its value is comparative — callback counts and handler work under the same stream — not a substitute for field INP data. The resize cell mutates a real element for `ResizeObserver` while dispatching marked synthetic window resize events for the listener strategies; it measures batching and callback counts, not a human window drag.

The older multi-language simulations remain available:

```bash
python extras/event-burst-simulation/src/debounce_throttle_simulation.py
node extras/event-burst-simulation/src/debounce-throttle-simulation.js
```

## Requirements

- Node.js 20+ for the mock-timer behavior matrix
- Python 3.10+ and Playwright for Python for the browser lab
- A JDK for the Java event-burst simulation
- React 18+ for the `useDebounce` hook
