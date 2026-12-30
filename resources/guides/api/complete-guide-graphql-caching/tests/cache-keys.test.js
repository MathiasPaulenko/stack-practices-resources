import { describe, expect, it } from 'vitest';
import {
  buildCatalogCacheKey,
  buildOperationCacheKey,
  canonicalize,
} from '../src/cache-keys.mjs';

const query = `query CatalogScreen($first: Int!, $locale: String!) {
  products(first: $first, locale: $locale) { id name price }
}`;

describe('cache key contract', () => {
  it('canonicalizes object keys so variable order does not split the cache', () => {
    expect(canonicalize({ first: 5, locale: 'en' })).toEqual(canonicalize({ locale: 'en', first: 5 }));
    expect(JSON.stringify(canonicalize({ b: 1, a: { d: 2, c: 3 } }))).toBe('{"a":{"c":3,"d":2},"b":1}');
  });

  it('hashes the operation instead of exposing the document or credentials in the key', () => {
    const key = buildOperationCacheKey({
      query,
      operationName: 'CatalogScreen',
      variables: { first: 5, locale: 'en' },
      userId: 'user-alice',
      tenant: 'tenant-a',
      locale: 'en',
      dataVersion: 1,
    });

    expect(key).toMatch(/^op:v1:[a-f0-9]{64}$/);
    expect(key).not.toContain('user-alice');
    expect(key).not.toContain('Bearer');
    expect(key).not.toContain(query);
  });

  it('normalizes whitespace so formatting does not fragment equivalent operations', () => {
    const compact = 'query CatalogScreen($first:Int!,$locale:String!){products(first:$first,locale:$locale){id name price}}';
    const base = {
      operationName: 'CatalogScreen',
      variables: { first: 5, locale: 'en' },
      userId: 'user-alice',
      tenant: 'tenant-a',
      locale: 'en',
      dataVersion: 1,
    };

    expect(buildOperationCacheKey({ ...base, query })).toBe(buildOperationCacheKey({ ...base, query: compact }));
  });

  it('preserves selection order instead of collapsing it into one canonical form', () => {
    const reordered = query.replace('id name price', 'name id price');
    const base = {
      operationName: 'CatalogScreen',
      variables: { first: 5, locale: 'en' },
      userId: 'user-alice',
      tenant: 'tenant-a',
      locale: 'en',
      dataVersion: 1,
    };

    expect(buildOperationCacheKey({ ...base, query })).not.toBe(buildOperationCacheKey({ ...base, query: reordered }));
  });

  it('keeps the requested operation name in the key material', () => {
    const base = {
      query,
      variables: { first: 5, locale: 'en' },
      userId: 'user-alice',
      tenant: 'tenant-a',
      locale: 'en',
      dataVersion: 1,
    };

    expect(buildOperationCacheKey({ ...base, operationName: 'CatalogScreen' })).not.toBe(
      buildOperationCacheKey({ ...base, operationName: 'OtherOperation' }),
    );
  });

  it('produces the vulnerable shared key across users and the corrected isolated key', () => {
    const base = {
      query,
      operationName: 'AccountWidget',
      variables: {},
      tenant: 'tenant-a',
      locale: 'en',
      dataVersion: 1,
    };
    const vulnerableAlice = buildOperationCacheKey({ ...base, userId: 'user-alice', includeIdentity: false });
    const vulnerableBob = buildOperationCacheKey({ ...base, userId: 'user-bob', includeIdentity: false });
    const correctedAlice = buildOperationCacheKey({ ...base, userId: 'user-alice' });
    const correctedBob = buildOperationCacheKey({ ...base, userId: 'user-bob' });

    expect(vulnerableAlice).toBe(vulnerableBob);
    expect(correctedAlice).not.toBe(correctedBob);
  });

  it('includes locale and data version in versioned catalog keys', () => {
    const key = buildCatalogCacheKey({ strategy: 'versioned', locale: 'es', first: 5, dataVersion: 7 });
    expect(key).toBe('catalog:versioned:v7:es:5');
    expect(buildCatalogCacheKey({ strategy: 'ttl', locale: 'es', first: 5, dataVersion: 7 })).toBe('catalog:ttl:es:5');
  });
});
