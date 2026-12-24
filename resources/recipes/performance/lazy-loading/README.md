# Lazy Loading — Companion Lab

Runnable examples and measurements for the [Lazy Loading](https://stackpractices.com/recipes/lazy-loading/) recipe on StackPractices.

The repository has two layers:

- a small offline demo for experimenting with IntersectionObserver by hand;
- a reproducible browser lab that measures initial image requests, `rootMargin` lead time, CLS, hero LCP, deferred component chunks, cursor-paginated data requests, and three failure modes.

## Quick start

```bash
npm install
npm run verify
```

`npm run verify` regenerates the deterministic SVG fixtures, builds the React examples, runs the browser lab, writes `results/lazy-loading-lab.json`, and renders the evidence SVGs in `results/`.

`node scripts/capture-visual-evidence.mjs` records the two video artifacts embedded in the recipe: the side-by-side `rootMargin` scroll comparison and the reserved/unreserved CLS comparison. It writes the MP4s, WebP posters, and `results/visual-evidence.json` with the per-capture resource timings, and fails if the captured behavior contradicts the claims (for example, if the `rootMargin: 600px` target is not already complete when it enters view).

The lab uses the Chrome or Edge executable installed on the machine. If it is not in a standard location, set `CHROME_PATH` first.

## Manual demo

```bash
python make-placeholders.py
python -m http.server 8080
```

Open `http://localhost:8080/index.html`, throttle the network in DevTools, and scroll slowly. The counter shows how many images have been requested.

Useful changes:

- Change `rootMargin` in the `initLazyImages()` call inside `index.html` from `200px` to `0px` and scroll fast.
- Remove the `width`/`height` attributes from one image and watch the layout move when it arrives.
- Break one `data-src` path to see the fallback image.

## Main files

| File | Purpose |
|------|---------|
| `examples/native-images.html` | Minimal native eager/lazy image example with reserved dimensions |
| `intersection-observer.js` | Reusable observer with feature detection, `rootMargin`, cleanup, and fallback image support |
| `LazyComponents.jsx` + `HeavyPanel.jsx` | `React.lazy` + `Suspense` with a chunk error boundary |
| `use-infinite-list.jsx` | TanStack Query infinite query with cursor pagination, sentinel loading, and next-page error handling |
| `fixtures/` | Controlled HTML/JSX pages loaded by the browser lab |
| `scripts/run-lab.mjs` | Local server plus Playwright measurements |
| `scripts/capture-visual-evidence.mjs` | Records the recipe's video evidence with Playwright `recordVideo` plus ffmpeg |
| `fixtures/capture-io-split.html` | Single-document, two-column scroll fixture; one animation loop keeps both panels synchronized by construction |
| `fixtures/capture-cls-split.html` | Side-by-side reserved/unreserved CLS capture fixture |
| `results/captures/` | Versioned MP4 evidence and WebP posters |
| `results/visual-evidence.json` | Capture methodology and per-capture resource timings |
| `scripts/verify-examples.mjs` | Build and source-level checks for the copyable examples |
| `scripts/render_lab_svgs.py` | Renders the bilingual desktop/mobile evidence SVGs from the JSON results |
| `results/lazy-loading-lab.json` | Versioned raw and median measurements |

## Methodology

The measurements are controlled local-browser evidence, not field Core Web Vitals data. Each run uses the same deterministic SVG payloads, viewport, scroll script, local server, and browser. Image and interaction scenarios run three times; timing and layout scenarios run five times. The JSON keeps the individual runs and the medians.

The lab separates claims that are often conflated:

- initial request/byte savings;
- when an IntersectionObserver fetch starts relative to visibility;
- layout shift with and without reserved dimensions;
- LCP for an in-viewport hero;
- deferred JavaScript and API requests;
- behavior when IntersectionObserver is missing, a chunk 404s, or the next data page returns 500.

A failed next page keeps the already-rendered rows visible and shows an inline retry. The guard in `use-infinite-list.jsx` also stops the sentinel observer from entering a retry loop while it remains visible.

### Why the scroll video uses scroll containers

`rootMargin` is not applied when the target and the observer root live in different frames, so a two-iframe comparison cannot demonstrate the prefetch. Instead, `fixtures/capture-io-split.html` places both columns in one document and roots each observer at its own scroll container, the same pattern lazy loading inside scrollable panels uses in production. One `requestAnimationFrame` loop scrolls both columns to identical positions, so the side-by-side panels cannot drift apart; the server delay and the per-column cache keys are identical. The recording is a real single capture of that page, trimmed at the capture-only sync marker flash, not a composite of two recordings.
