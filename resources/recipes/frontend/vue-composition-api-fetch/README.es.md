# Obtención de Datos con Vue 3 Composition API

Companion ejecutable de la receta de StackPractices
[Obtención de Datos con Vue 3 Composition API](https://stackpractices.com/es/recipes/vue-composition-api-fetch/).

## Archivos

| Archivo | Qué hace |
|---|---|
| `composables/useFetch.mjs` | Composable de fetch genérico — `toValue()` desenvuelve URLs ref, computed y getter; repite la petición al cambiar. |
| `composables/useSearch.mjs` | Composable de búsqueda con watcher con debounce. |
| `composables/usePagination.mjs` | Paginador donde un solo `watch` posee la petición — sin peticiones duplicadas. |
| `demo.mjs` | Ejecuta los tres en Node puro (la reactividad de Vue no necesita DOM) contra un `fetch` simulado. |

## Ejecutar

```bash
npm install
npm run demo
```

Salida esperada: usuario obtenido, re-obtenido al cambiar `userId`, una llamada
de búsqueda con debounce, y exactamente una petición por cambio de página.

En una app real los composables se usan dentro de `setup()` (o `<script setup>`),
donde también aplican `onMounted`/`onScopeDispose`.
