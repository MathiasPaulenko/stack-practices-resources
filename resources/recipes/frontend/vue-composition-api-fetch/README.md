# Data Fetching with Vue 3 Composition API

Runnable companion for the StackPractices recipe
[Data Fetching with Vue 3 Composition API](https://stackpractices.com/recipes/vue-composition-api-fetch/).

## Files

| File | What it does |
|---|---|
| `composables/useFetch.mjs` | Generic fetch composable — `toValue()` unwraps ref, computed, and getter URLs; re-fetches on change. |
| `composables/useSearch.mjs` | Search composable with a debounced watcher. |
| `composables/usePagination.mjs` | Pager where a single `watch` owns the fetch — no duplicate requests. |
| `demo.mjs` | Runs all three in plain Node (Vue's reactivity needs no DOM) against a stubbed `fetch`. |

## Run

```bash
npm install
npm run demo
```

Expected output: user fetched, re-fetched on `userId` change, one debounced
search call, and exactly one request per page change.

In a real app the composables are used inside `setup()` (or `<script setup>`),
where `onMounted`/`onScopeDispose` also apply.
