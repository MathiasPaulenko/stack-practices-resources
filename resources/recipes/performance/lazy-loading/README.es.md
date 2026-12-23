# Lazy Loading — Laboratorio companion

Ejemplos ejecutables y mediciones para la receta [Lazy Loading](https://stackpractices.com/es/recipes/lazy-loading/) de StackPractices.

El repositorio tiene dos capas:

- una demo offline pequeña para experimentar a mano con IntersectionObserver;
- un laboratorio de navegador reproducible que mide requests iniciales de imágenes, antelación por `rootMargin`, CLS, LCP del hero, chunks diferidos de componentes, requests de datos paginados por cursor y tres modos de fallo.

## Inicio rápido

```bash
npm install
npm run verify
```

`npm run verify` regenera los fixtures SVG deterministas, compila los ejemplos React, ejecuta el laboratorio de navegador, escribe `results/lazy-loading-lab.json` y renderiza los SVG de evidencia en `results/`.

El laboratorio usa el ejecutable de Chrome o Edge instalado en la máquina. Si no está en una ubicación estándar, define primero `CHROME_PATH`.

## Demo manual

```bash
python make-placeholders.py
python -m http.server 8080
```

Abre `http://localhost:8080/index.html`, limita la red en DevTools y haz scroll despacio. El contador muestra cuántas imágenes se han pedido.

Cambios útiles:

- Cambia `rootMargin` en la llamada a `initLazyImages()` dentro de `index.html` de `200px` a `0px` y haz scroll rápido.
- Quita los atributos `width`/`height` de una imagen y observa cómo se mueve el layout cuando llega.
- Rompe una ruta `data-src` para ver la imagen fallback.

## Archivos principales

| Archivo | Propósito |
|---------|-----------|
| `examples/native-images.html` | Ejemplo mínimo de imágenes nativas eager/lazy con dimensiones reservadas |
| `intersection-observer.js` | Observer reutilizable con feature detection, `rootMargin`, limpieza y soporte de imagen fallback |
| `LazyComponents.jsx` + `HeavyPanel.jsx` | `React.lazy` + `Suspense` con error boundary para chunks |
| `use-infinite-list.jsx` | Infinite query de TanStack Query con paginación por cursor, carga por centinela y manejo de errores de la página siguiente |
| `fixtures/` | Páginas HTML/JSX controladas que carga el laboratorio |
| `scripts/run-lab.mjs` | Servidor local y mediciones con Playwright |
| `scripts/verify-examples.mjs` | Build y comprobaciones de los ejemplos copiables |
| `scripts/render_lab_svgs.py` | Renderiza los SVG de evidencia bilingües desktop/mobile desde el JSON de resultados |
| `results/lazy-loading-lab.json` | Mediciones crudas y medianas versionadas |

## Metodología

Las mediciones son evidencia controlada de navegador local, no datos de campo de Core Web Vitals. Cada corrida usa los mismos payloads SVG deterministas, viewport, script de scroll, servidor local y navegador. Los escenarios de imágenes e interacción se ejecutan tres veces; los de timing y layout, cinco. El JSON conserva las corridas individuales y las medianas.

El laboratorio separa afirmaciones que suelen mezclarse:

- ahorro inicial de requests/bytes;
- cuándo empieza un fetch de IntersectionObserver respecto de la visibilidad;
- layout shift con y sin dimensiones reservadas;
- LCP de un hero dentro del viewport;
- requests diferidas de JavaScript y API;
- comportamiento cuando falta IntersectionObserver, un chunk devuelve 404 o la página siguiente de datos devuelve 500.

Una página siguiente fallida mantiene visibles las filas ya renderizadas y muestra un retry inline. La guarda de `use-infinite-list.jsx` también evita que el observer del centinela entre en un bucle de reintentos mientras sigue visible.
