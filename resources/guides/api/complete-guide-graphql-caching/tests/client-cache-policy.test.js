import { describe, expect, it } from 'vitest';
import { cacheTypePolicies } from '../src/client-cache-policy.mjs';

describe('client cache type policies', () => {
  it('normalizes products by id and keeps catalog lists keyed by arguments', () => {
    expect(cacheTypePolicies.Product.keyFields).toEqual(['id']);
    expect(cacheTypePolicies.Query.fields.products.keyArgs).toEqual(['first', 'locale']);
  });

  it('replaces a paginated list instead of concatenating stale positions', () => {
    const merge = cacheTypePolicies.Query.fields.products.merge;
    expect(merge([{ id: 'old' }], [{ id: 'new' }])).toEqual([{ id: 'new' }]);
  });
});
