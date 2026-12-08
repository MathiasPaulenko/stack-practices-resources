# Bundle size, measured instead of guessed

Companion code for [Bundle Size Optimization: What the Build Output Actually Proves](https://stackpractices.com/guides/complete-guide-bundle-size-optimization/) on StackPractices.

This repository is the measurement lab behind the guide. It builds the same small dashboard fixture with webpack, Vite, and bare Rollup, then records emitted JavaScript bytes, gzip/Brotli transfer size, initial-versus-lazy bytes, chunk counts, cache invalidation, and one webpack module-level regression diff.

## Setup

```bash
npm install
```

The published run used Node.js v26.13.1 on Windows 11. The waterfall capture also needs Chrome, Edge, or Chromium; set `CHROME_PATH` if the binary is not in a standard location. Exact package versions are pinned in `package.json`; the measurement JSON also records the dependency set and generation date.

Vite is version 8.3.8 in this lab, which means the Vite column is the current rolldown-powered production pipeline, not classic Rollup internals. The bare Rollup column uses Rollup 4.68.9 directly. Treat cross-tool differences as pipeline differences, not as a pure benchmark of compiler quality.

## Reproduce the measurements

```bash
npm run build:matrix       # 48 production builds -> results/bundle-matrix.json
npm run build:cache-churn  # one-line change, with and without a vendor chunk
npm run diff:regression    # webpack before/after stats diff
npm run build:charts       # regenerate the matrix/cache SVG evidence
npm run capture:waterfall    # real browser Resource Timing capture for 1 vs 40 chunks
npm run build:regression-treemap # regression treemap from webpack stats
npm run build:compression-chart # minified vs gzip vs Brotli chart
npm run build:churn-filemap   # file-level cache invalidation map
```

Or run everything:

```bash
npm run measure
```

Generated build output goes to `dist/` and is ignored by git. The committed evidence lives in `results/`:

- `bundle-matrix.json` and `bundle-matrix.csv` — one row per bundler/scenario, with total, initial, gzip, and Brotli bytes.
- `bundle-matrix-files.json` — file-level detail behind every row.
- `cache-churn.json` — content-hash reuse and invalidated bytes after a one-line app change.
- `regression-diff.json` plus the two webpack stats files — source-size deltas used to locate a regression.
- `chunk-waterfall.json` — real browser Resource Timing entries for the 1-, 8-, and 40-chunk report routes. The local harness adds 20 ms of controlled server latency so request waves are visible; treat timings as laboratory values, while request count and fan-out are the durable evidence.
- `bundle-*.svg` — charts generated from those JSON files, in English and Spanish, desktop and mobile compositions.

## What the fixture is

The fixture is intentionally small enough to inspect. It models a dependency-heavy dashboard route:

- `src/lib/heavy-format.js` uses Moment and Lodash the way older enterprise code often does.
- `src/lib/swapped-format.js` performs the same job with date-fns and named lodash-es imports.
- `src/entries/route-split*.js` keeps the dashboard shell upfront and loads the report route dynamically.
- `src/report/` contains the same report code arranged as one consolidated module, eight groups, or forty tiny modules.
- `fixture-packages/` contains local barrel packages used to separate pure re-exports from a barrel whose module evaluation has a real side effect.
- `date-fns-v2` and `date-fns-v3` are npm aliases. They force two versions into one build so the duplicate-dependency cost is reproducible; in a real application the duplicate usually arrives transitively.

This is not a React rendering benchmark and it is not a claim that one bundler is “better” than another. It isolates build-output behavior. Webpack's Moment baseline is larger because webpack includes Moment's locale context; that is exactly the kind of artifact a bundle analyzer catches before a dependency audit starts.

## Definitions used in the data

- `totalBytes`: sum of emitted `.js` files, minified but uncompressed.
- `initialBytes`: the entry chunk plus statically imported chunks. Dynamic chunks are lazy bytes.
- `gzipBytes`: gzip level 9, measured per emitted file and summed.
- `brotliBytes`: Brotli quality 11, measured per emitted file and summed.
- Cache reuse: a file counts as reusable only when its content-hash filename is identical between builds.

Compression numbers are transfer-size estimates, not server configuration advice. Your CDN or reverse proxy decides what is actually sent.

## Caveats

- Webpack uses its production minimizer, Vite uses esbuild minification, and bare Rollup uses `@rollup/plugin-terser`. That mirrors common production pipelines but means minifier choice is part of the result.
- webpack stats module sizes are source sizes before final minification. Use them to find the offender, then verify the emitted-byte delta.
- Parse and execution cost are deliberately not inferred from bytes. They depend on device, browser, cache state, and main-thread contention; measure them separately in the browser you support.
