import DataLoader from 'dataloader';
import { print } from 'graphql';
import { buildCatalogCacheKey, buildOperationCacheKey } from './cache-keys.mjs';

const CATEGORY_ENTITY_TTL_SECONDS = 30;

export function createLoaders({ db, cache, state, cacheMode }) {
  return {
    category: new DataLoader(async (categoryIds) => {
      if (cacheMode !== 'redis') {
        return db.getCategories(categoryIds);
      }

      const keys = categoryIds.map((id) => `catalog:entity:category:${id}`);
      const cached = await cache.mGetJson(keys);
      const missingPositions = [];
      const missingIds = [];

      cached.forEach((value, index) => {
        if (value) {
          state.cacheHits += 1;
        } else {
          state.cacheMisses += 1;
          missingPositions.push(index);
          missingIds.push(categoryIds[index]);
        }
      });

      if (missingIds.length > 0) {
        const fresh = await db.getCategories(missingIds);
        await Promise.all(fresh.map((category, index) => {
          const id = missingIds[index];
          return category
            ? cache.setJson(`catalog:entity:category:${id}`, category, { ttlSeconds: CATEGORY_ENTITY_TTL_SECONDS })
            : Promise.resolve();
        }));
        missingPositions.forEach((position, index) => {
          cached[position] = fresh[index];
        });
      }

      return cached;
    }),
  };
}

function catalogCacheOptions(strategy) {
  if (strategy === 'ttl') {
    return { ttlSeconds: 2 };
  }
  return { ttlSeconds: 30 };
}

async function invalidateCatalog({ cache, state }) {
  if (state.invalidationMode === 'event') {
    await cache.deletePattern('catalog:event:*');
  }
  if (state.invalidationMode === 'versioned') {
    state.dataVersion += 1;
  }
}

async function readCatalog({ db, cache, state, cacheMode, args }) {
  if (cacheMode !== 'redis') {
    return db.listProducts(args);
  }

  const key = buildCatalogCacheKey({
    strategy: state.invalidationMode,
    locale: args.locale,
    first: args.first,
    dataVersion: state.dataVersion,
  });
  const cached = await cache.getJson(key);
  if (cached) {
    state.cacheHits += 1;
    return cached;
  }

  state.cacheMisses += 1;
  const fresh = await db.listProducts(args);
  await cache.setJson(key, fresh, catalogCacheOptions(state.invalidationMode));
  return fresh;
}

async function readViewerWithOperationCache({ db, cache, state, context, info }) {
  const user = context.user;
  if (!user) {
    return null;
  }
  if (state.operationCacheMode === 'off') {
    return db.getUser(user.id);
  }

  const includeIdentity = state.operationCacheMode === 'correct';
  const key = buildOperationCacheKey({
    query: print(info.operation),
    operationName: info.operation.name?.value ?? '',
    variables: info.variableValues,
    userId: user.id,
    tenant: user.tenant,
    locale: user.locale,
    dataVersion: 1,
    includeIdentity,
  });
  state.operationKeys.add(key);

  const cached = await cache.getJson(key);
  if (cached) {
    state.cacheHits += 1;
    return cached;
  }

  state.cacheMisses += 1;
  const fresh = db.getUser(user.id);
  await cache.setJson(key, fresh, { ttlSeconds: 30 });
  return fresh;
}

export function createResolvers({ db, cache, state, cacheMode }) {
  return {
    Query: {
      products: (_parent, args) => readCatalog({ db, cache, state, cacheMode, args }),
      viewer: (_parent, _args, context, info) => readViewerWithOperationCache({ db, cache, state, context, info }),
      labStats: () => ({
        dbQueries: state.dbQueries,
        cacheHits: state.cacheHits,
        cacheMisses: state.cacheMisses,
        dataVersion: state.dataVersion,
        invalidationMode: state.invalidationMode,
        operationCacheMode: state.operationCacheMode,
      }),
      operationCacheKeys: () => [...state.operationKeys],
    },
    Product: {
      category: (product, _args, context) => {
        if (cacheMode === 'none') {
          return db.getCategory(product.categoryId);
        }
        return context.loaders.category.load(product.categoryId);
      },
    },
    Mutation: {
      updateProductPrice: async (_parent, { id, price }) => {
        const product = db.updateProductPrice(id, price);
        await invalidateCatalog({ cache, state });
        return product;
      },
      configureLab: async (_parent, { invalidationMode, operationCacheMode, catalogDelayMs }) => {
        if (!['ttl', 'event', 'versioned'].includes(invalidationMode)) {
          throw new Error(`Unknown invalidation mode ${invalidationMode}`);
        }
        if (!['off', 'vulnerable', 'correct'].includes(operationCacheMode)) {
          throw new Error(`Unknown operation cache mode ${operationCacheMode}`);
        }
        state.invalidationMode = invalidationMode;
        state.operationCacheMode = operationCacheMode;
        state.catalogDelayMs = catalogDelayMs ?? 0;
        return true;
      },
      resetLab: async () => {
        state.dbQueries = 0;
        state.dbOperations = [];
        state.cacheHits = 0;
        state.cacheMisses = 0;
        state.dataVersion = 1;
        state.catalogDelayMs = 0;
        state.operationKeys.clear();
        db.reset();
        return true;
      },
      flushLabCache: async () => {
        await cache.flushLabKeys();
        return true;
      },
    },
  };
}
