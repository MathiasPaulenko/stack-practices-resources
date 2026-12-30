const baseProducts = [
  { id: '1', categoryId: 'c1', price: 79, name: { en: 'Wireless mouse', es: 'Mouse inalámbrico' } },
  { id: '2', categoryId: 'c2', price: 149, name: { en: 'Mechanical keyboard', es: 'Teclado mecánico' } },
  { id: '3', categoryId: 'c3', price: 229, name: { en: 'USB-C monitor', es: 'Monitor USB-C' } },
  { id: '4', categoryId: 'c4', price: 119, name: { en: 'NVMe enclosure', es: 'Carcasa NVMe' } },
  { id: '5', categoryId: 'c5', price: 99, name: { en: 'Laptop stand', es: 'Soporte para laptop' } },
  { id: '6', categoryId: 'c6', price: 59, name: { en: 'GaN charger', es: 'Cargador GaN' } },
];

const categories = new Map([
  ['c1', { id: 'c1', name: 'Accessories' }],
  ['c2', { id: 'c2', name: 'Input devices' }],
  ['c3', { id: 'c3', name: 'Displays' }],
  ['c4', { id: 'c4', name: 'Storage' }],
  ['c5', { id: 'c5', name: 'Ergonomics' }],
  ['c6', { id: 'c6', name: 'Power' }],
]);

const users = new Map([
  ['user-alice', { id: 'user-alice', name: 'Alice', tier: 'admin', tenant: 'tenant-a', locale: 'en' }],
  ['user-bob', { id: 'user-bob', name: 'Bob', tier: 'member', tenant: 'tenant-b', locale: 'es' }],
]);

const clone = (value) => JSON.parse(JSON.stringify(value));

export function createCatalogData(state) {
  const products = baseProducts.map((product) => ({ ...product, name: { ...product.name } }));

  const record = (operation) => {
    state.dbQueries += 1;
    state.dbOperations.push(operation);
  };

  return {
    async listProducts({ first = 5, locale = 'en' }) {
      record('products.list');
      if (state.catalogDelayMs > 0) {
        await new Promise((resolve) => setTimeout(resolve, state.catalogDelayMs));
      }
      return products.slice(0, first).map((product) => ({
        id: product.id,
        categoryId: product.categoryId,
        price: product.price,
        name: product.name[locale] ?? product.name.en,
      }));
    },
    getCategory(id) {
      record(`category.get.${id}`);
      return clone(categories.get(id) ?? null);
    },
    getCategories(ids) {
      record(`category.batch.${ids.join(',')}`);
      return ids.map((id) => clone(categories.get(id) ?? null));
    },
    getUser(id) {
      return clone(users.get(id) ?? null);
    },
    updateProductPrice(id, price) {
      const product = products.find((candidate) => candidate.id === String(id));
      if (!product) {
        throw new Error(`Unknown product ${id}`);
      }
      product.price = price;
      return {
        id: product.id,
        categoryId: product.categoryId,
        price: product.price,
        name: product.name.en,
      };
    },
    reset() {
      const first = products.find((product) => product.id === '1');
      first.price = 79;
    },
  };
}

export function createLabState() {
  return {
    dbQueries: 0,
    dbOperations: [],
    cacheHits: 0,
    cacheMisses: 0,
    dataVersion: 1,
    invalidationMode: 'ttl',
    operationCacheMode: 'off',
    catalogDelayMs: 0,
    redisKeys: new Set(),
    operationKeys: new Set(),
  };
}
