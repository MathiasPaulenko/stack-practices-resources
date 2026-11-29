# Configuración Estricta de TypeScript ESLint

Ejemplos de [stackpractices.com/es/recipes/typescript-eslint-strict-config/](https://stackpractices.com/es/recipes/typescript-eslint-strict-config/).

| Archivo | Muestra |
|---------|---------|
| `eslint.config.strict.js` | `strictTypeChecked` + reglas de tipos + overrides en tests |
| `eslint.config.fast.js` | `strict` sin reglas de tipos, para CI rápido |
| `eslint.config.react.js` | React + react-hooks sobre strict |
| `lint.yml` | Job de GitHub Actions: `eslint --max-warnings 0` + `tsc --noEmit` |

## Ejecutar

```bash
npm install --save-dev eslint typescript-eslint @eslint/js typescript
cp eslint.config.strict.js eslint.config.js
npx eslint . --max-warnings 0
```
