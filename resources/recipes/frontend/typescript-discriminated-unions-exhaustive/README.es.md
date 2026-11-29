# Comprobación Exhaustiva con Uniones Discriminadas

Ejemplos de [stackpractices.com/es/recipes/typescript-discriminated-unions-exhaustive/](https://stackpractices.com/es/recipes/typescript-discriminated-unions-exhaustive/).

| Archivo | Muestra |
|---------|---------|
| `exhaustive-reducer.ts` | Reducer `FetchState`/`FetchAction` con exhaustividad `never` |
| `use-async.tsx` | Hook `useAsync` de React sobre el mismo patrón |
| `zod-discriminated-union.ts` | `z.discriminatedUnion` para validación en runtime |

## Ejecutar

```bash
npx tsc --strict exhaustive-reducer.ts && node exhaustive-reducer.js
```

El ejemplo de Zod necesita `zod` en el proyecto. Quita un `case` y verás cómo `assertNever` deja de compilar — de eso va la cosa.
