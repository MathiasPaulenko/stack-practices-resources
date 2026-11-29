# Strict TypeScript ESLint Configuration

Examples for [stackpractices.com/recipes/typescript-eslint-strict-config/](https://stackpractices.com/recipes/typescript-eslint-strict-config/).

| File | Shows |
|------|-------|
| `eslint.config.strict.js` | `strictTypeChecked` + type-aware rules + test overrides |
| `eslint.config.fast.js` | `strict` without type-aware rules, for fast CI |
| `eslint.config.react.js` | React + react-hooks on top of strict |
| `lint.yml` | GitHub Actions job: `eslint --max-warnings 0` + `tsc --noEmit` |

## Run

```bash
npm install --save-dev eslint typescript-eslint @eslint/js typescript
cp eslint.config.strict.js eslint.config.js
npx eslint . --max-warnings 0
```
