// Exercises the composables in plain Node — ref/watch/computed work without a DOM.
// fetch is stubbed so no real API is needed.
import { ref, computed, nextTick } from "vue";
import { useFetch } from "./composables/useFetch.mjs";
import { useSearch } from "./composables/useSearch.mjs";
import { usePagination } from "./composables/usePagination.mjs";

const calls = [];
globalThis.fetch = async (url) => {
  calls.push(url);
  const fake = {
    "/api/users/1": { id: 1, name: "Ada", email: "ada@acme.dev" },
    "/api/users/2": { id: 2, name: "Linus", email: "linus@acme.dev" },
  };
  if (url.startsWith("/api/search")) return { ok: true, json: async () => [{ id: 1, title: "hit" }] };
  return { ok: true, json: async () => fake[url] ?? { items: [1, 2, 3], total: 30 } };
};

// 1. useFetch reacts to a getter URL
const userId = ref(1);
const { data } = useFetch(() => `/api/users/${userId.value}`);
await new Promise((r) => setTimeout(r, 0));
console.log("fetched:", data.value.name);
userId.value = 2;
await new Promise((r) => setTimeout(r, 0));
console.log("re-fetched on change:", data.value.name);

// 2. useSearch debounces query changes
const { query, results, search } = useSearch();
query.value = "a"; query.value = "ab"; query.value = "abc";
await new Promise((r) => setTimeout(r, 350));
console.log("debounced results:", results.value.length, "| fetch calls so far:", calls.length);

// 3. usePagination fires exactly one request per page change
let pageFetches = 0;
const pager = usePagination(async (p) => {
  pageFetches++;
  return { items: [`p${p}`], total: 30 };
}, 3);
await new Promise((r) => setTimeout(r, 0));
pager.next();
await new Promise((r) => setTimeout(r, 0));
console.log("page:", pager.page.value, "| requests for init+next:", pageFetches);
