# Construir Utility Types Reutilizables con Generics

Código de acompañamiento de la receta de StackPractices:
<https://stackpractices.com/es/recipes/typescript-utility-types-generics/>

## Contenido

- `utility-types.ts` — colección lista para usar de utility types reutilizables: `RequireFields`, `OptionalFields`, `PickByValue`, `OmitByValue`, `DeepPartial`, `DeepReadonly`, `Mutable`, `EventName`, `ApiResponse`, `RouteParams`, `ArrayElement`, `Awaited`, `FirstParam`, `AllParams`.
- `utility-types.test-d.ts` — pruebas a nivel de tipos que verifican que cada utility type produce la forma esperada, usando una comprobación `Equals` más aserciones `@ts-expect-error`.

## Uso

Copia `utility-types.ts` a tu proyecto, o importa lo que necesites:

```typescript
import type { RequireFields, DeepPartial } from "./utility-types";
```

## Verificación

Requiere TypeScript 4.5+ (`Awaited` depende del desenvolvimiento condicional recursivo).

```bash
npx tsc --strict --noEmit utility-types.test-d.ts
```

Si el archivo compila sin errores, cada utility type se comporta como está documentado, incluidos los casos negativos protegidos por `@ts-expect-error`.
