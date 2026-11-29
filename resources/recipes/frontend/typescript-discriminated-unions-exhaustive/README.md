# Exhaustive Type Checking with Discriminated Unions

Examples for [stackpractices.com/recipes/typescript-discriminated-unions-exhaustive/](https://stackpractices.com/recipes/typescript-discriminated-unions-exhaustive/).

| File | Shows |
|------|-------|
| `exhaustive-reducer.ts` | `FetchState`/`FetchAction` reducer with `never` exhaustiveness |
| `use-async.tsx` | `useAsync` React hook built on the same pattern |
| `zod-discriminated-union.ts` | `z.discriminatedUnion` for runtime validation at API boundaries |

## Run

```bash
npx tsc --strict exhaustive-reducer.ts && node exhaustive-reducer.js
```

The Zod example needs `zod` in the project. Try removing a `case` and watch `assertNever` fail to compile — that is the point.
