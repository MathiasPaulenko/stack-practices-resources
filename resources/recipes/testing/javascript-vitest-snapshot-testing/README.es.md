# Vitest Snapshot Testing para React — Proyecto complementario

Companion ejecutable de la [receta de StackPractices](https://stackpractices.com/es/recipes/javascript-vitest-snapshot-testing/). No es una colección de snippets ilustrativos: los tests, snapshots, la matriz de actualización y los diffs se generan con los scripts de este directorio.

## Requisitos

- Node.js 20 o superior
- npm 10 o superior

Las versiones exactas usadas para generar los artefactos están declaradas en `package.json` y bloqueadas en `package-lock.json`:

- Vitest 5.1.2
- React 19.3.1
- @testing-library/react 16.3.3
- jsdom 31.3.0

## Ejecutar el proyecto base

```bash
npm install
npm test
```

Resultado esperado: pasan 6 archivos de test y 8 tests. Los snapshots commiteados están junto a los tests en `src/__snapshots__/`; el snapshot HTML en archivo está en `src/snapshots/price-tag.html`.

Comandos útiles:

```bash
npm run test:watch
npm run test:update
```

`npm run test:update` ejecuta `vitest run --update=all`. Úsalo solo después de leer el diff renderizado; puede actualizar snapshots cambiados y eliminar archivos de snapshots obsoletos.

## Regenerar la evidencia

```bash
npm run evidence
```

El comando ejecuta primero la suite normal y después regenera:

- `artifacts/update-matrix.json` — 15 ejecuciones controladas con snapshots ausentes, cambiados y obsoletos bajo modo local, `CI=true`, `--update=new`, `--update=all` y `--update=none`.
- `artifacts/surface-comparison.json` — conteo de líneas y bytes para `document.body`, `container.firstChild`, `asFragment()` y `toMatchFileSnapshot()` sobre el mismo render del componente.
- `artifacts/mismatch-diff.txt` — salida real del fallo cuando el HTML renderizado ya no coincide con el `.snap` aprobado.
- `artifacts/approved-update.diff` — cambio escrito en el `.snap` después del comando de actualización.
- `artifacts/inline-autofill.diff` — edición que Vitest hace en el archivo de test cuando rellena un inline snapshot vacío.
- `artifacts/lifecycle-provenance.json` — entorno y metodología de los artefactos del ciclo de vida.

El runner copia los fixtures en `.tmp/` antes de ejecutarlos y los corre con `vitest.scenario.config.ts`; la config principal excluye `.tmp/` para que los fixtures temporales no se filtren en la suite normal. No muta los ejemplos canónicos de `src/`. `.tmp/` es trabajo local y está gitignored a propósito.

## Qué mostró la matriz en este entorno

- Un snapshot ausente se escribe y pasa en una ejecución local, pero falla en CI y con `--update=none`.
- Un snapshot cambiado falla en modo local por defecto, CI, `--update=new` y `--update=none`; solo `--update=all` lo reescribe.
- Un snapshot obsoleto pasa como advertencia en una ejecución local por defecto, falla en CI y con `--update=none`, y `--update=all` lo elimina.

Lee las filas completas, comandos, códigos de salida y extractos en `artifacts/update-matrix.json`; no tomes este resumen como la evidencia.

## Simular CI en local

Shells POSIX:

```bash
CI=true npx vitest run
```

PowerShell:

```powershell
$env:CI = 'true'
npx vitest run
Remove-Item Env:CI
```

El script de la matriz define la variable de entorno dentro del proceso hijo, así que se comporta igual en Windows y en sistemas POSIX.

## Archivos recomendados para empezar

- `src/PriceTag.tsx` y `src/PriceTag.test.tsx` — el test snapshot más pequeño completo para un componente React.
- `src/PriceTag.surface.test.tsx` — fixture detrás de la comparación de superficies.
- `src/receipt.ts` y `src/receipt.test.ts` — property matchers para IDs y timestamps inestables.
- `src/OrderStatus.tsx` y `src/OrderStatus.test.tsx` — render async determinista mediante datos inyectados.
- `src/assetMetadataSerializer.ts` y `src/assetMetadata.test.ts` — serializer personalizado que normaliza rutas dependientes de la máquina antes de aprobarlas.
- `scripts/run-update-matrix.mjs` — experimento reproducible de los modos de actualización.
