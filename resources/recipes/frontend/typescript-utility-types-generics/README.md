# Build Reusable Utility Types with Generics

Companion code for the StackPractices recipe:
<https://stackpractices.com/recipes/typescript-utility-types-generics/>

## Contents

- `utility-types.ts` — a drop-in collection of reusable utility types: `RequireFields`, `OptionalFields`, `PickByValue`, `OmitByValue`, `DeepPartial`, `DeepReadonly`, `Mutable`, `EventName`, `ApiResponse`, `RouteParams`, `ArrayElement`, `Awaited`, `FirstParam`, `AllParams`.
- `utility-types.test-d.ts` — type-level tests that verify each utility type produces the expected shape, using an `Equals` check plus `@ts-expect-error` assertions.

## Usage

Copy `utility-types.ts` into your project, or import what you need:

```typescript
import type { RequireFields, DeepPartial } from "./utility-types";
```

## Verify

Requires TypeScript 4.5+ (`Awaited` relies on recursive conditional unwrapping).

```bash
npx tsc --strict --noEmit utility-types.test-d.ts
```

If the file compiles without errors, every utility type behaves as documented — including the negative cases guarded by `@ts-expect-error`.
