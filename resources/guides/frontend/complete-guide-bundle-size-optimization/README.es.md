# Bundle size medido, no adivinado

Código companion de [Bundle Size Optimization: What the Build Output Actually Proves](https://stackpractices.com/es/guides/complete-guide-bundle-size-optimization/) en StackPractices.

Este repositorio es el laboratorio de medición detrás de la guía. Compila el mismo dashboard pequeño con webpack, Vite y Rollup directo, y registra bytes JavaScript emitidos, tamaño gzip/Brotli, bytes iniciales frente a lazy, número de chunks, invalidación de cache y un diff de regresión a nivel de módulo en webpack.

## Instalación

```bash
npm install
```

La corrida publicada usó Node.js v26.13.1 en Windows 11. La captura del waterfall también necesita Chrome, Edge o Chromium; define `CHROME_PATH` si el binario no está en una ubicación estándar. Las versiones exactas están fijadas en `package.json`; el JSON de medición también registra el conjunto de dependencias y la fecha de generación.

Vite es la versión 8.3.8 en este laboratorio, así que la columna de Vite representa la pipeline de producción actual basada en rolldown, no los internos clásicos de Rollup. La columna de Rollup usa Rollup 4.68.9 directamente. Interpreta las diferencias entre herramientas como diferencias de pipeline, no como un benchmark puro de calidad de compilador.

## Reproducir las mediciones

```bash
npm run build:matrix       # 48 builds de producción -> results/bundle-matrix.json
npm run build:cache-churn  # cambio de una línea, con y sin vendor chunk
npm run diff:regression    # diff before/after de stats de webpack
npm run build:charts       # regenera los SVG de matriz/cache
npm run capture:waterfall    # captura Resource Timing real de 1 vs 40 chunks
npm run build:regression-treemap # treemap de regresión desde stats de webpack
npm run build:compression-chart # gráfico minificado vs gzip vs Brotli
npm run build:churn-filemap   # mapa de invalidación de caché por archivo
```

O ejecuta todo:

```bash
npm run measure
```

El output generado va a `dist/` y está ignorado por git. La evidencia commiteada vive en `results/`:

- `bundle-matrix.json` y `bundle-matrix.csv` — una fila por bundler/escenario, con bytes totales, iniciales, gzip y Brotli.
- `bundle-matrix-files.json` — detalle archivo por archivo detrás de cada fila.
- `cache-churn.json` — reutilización por content-hash y bytes invalidados tras un cambio de una línea.
- `regression-diff.json` más los dos archivos de stats de webpack — deltas de tamaño fuente usados para localizar una regresión.
- `chunk-waterfall.json` — entradas reales de Resource Timing para las rutas de 1, 8 y 40 chunks. El harness local añade 20 ms de latencia controlada para hacer visibles las oleadas; los tiempos son valores de laboratorio, mientras el conteo y fan-out de requests son la evidencia durable.
- `bundle-*.svg` — gráficos generados desde esos JSON, en inglés y español, con composición desktop y móvil.

## Qué es el fixture

El fixture es pequeño a propósito para poder inspeccionarlo. Modela una ruta de dashboard cargada de dependencias:

- `src/lib/heavy-format.js` usa Moment y Lodash como suele hacerlo código empresarial antiguo.
- `src/lib/swapped-format.js` hace el mismo trabajo con date-fns e imports nombrados de lodash-es.
- `src/entries/route-split*.js` deja el shell del dashboard upfront y carga la ruta de reporte dinámicamente.
- `src/report/` contiene el mismo código de reporte organizado como un módulo consolidado, ocho grupos o cuarenta módulos pequeños.
- `fixture-packages/` contiene paquetes barrel locales para separar re-exports puros de un barrel cuya evaluación tiene un side effect real.
- `date-fns-v2` y `date-fns-v3` son aliases de npm. Fuerzan dos versiones en un mismo build para hacer reproducible el coste de una dependencia duplicada; en una aplicación real el duplicado suele llegar de forma transitiva.

Esto no es un benchmark de rendering de React ni una afirmación de que un bundler sea “mejor” que otro. Aísla comportamiento del output de build. El baseline de webpack con Moment es mayor porque webpack incluye el contexto de locales de Moment; exactamente el tipo de artefacto que un bundle analyzer debe mostrar antes de empezar una auditoría de dependencias.

## Definiciones usadas en los datos

- `totalBytes`: suma de archivos `.js` emitidos, minificados pero sin comprimir.
- `initialBytes`: chunk de entrada más chunks importados estáticamente. Los chunks dinámicos son bytes lazy.
- `gzipBytes`: gzip nivel 9, medido por archivo emitido y sumado.
- `brotliBytes`: Brotli calidad 11, medido por archivo emitido y sumado.
- Reutilización de cache: un archivo cuenta como reutilizable solo cuando su filename con content-hash es idéntico entre builds.

Las cifras de compresión son estimaciones de transferencia, no consejos de configuración de servidor. Tu CDN o reverse proxy decide qué se envía realmente.

## Caveats

- Webpack usa su minimizer de producción, Vite usa minificación esbuild y Rollup directo usa `@rollup/plugin-terser`. Eso refleja pipelines comunes de producción, pero significa que el minifier forma parte del resultado.
- Los tamaños de módulo en webpack stats son tamaños fuente antes de la minificación final. Úsalos para encontrar al responsable y verifica después el delta en bytes emitidos.
- El coste de parse y ejecución no se infiere de los bytes. Depende del dispositivo, navegador, estado de cache y contención del main thread; mídelo aparte en el navegador que soportes.
