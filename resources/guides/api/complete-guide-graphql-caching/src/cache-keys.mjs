import { createHash } from 'node:crypto';
import { parse, print } from 'graphql';

export function canonicalizeQueryDocument(query) {
  return print(parse(query));
}

export function canonicalize(value) {
  if (Array.isArray(value)) {
    return value.map(canonicalize);
  }
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.keys(value)
        .filter((key) => value[key] !== undefined)
        .sort()
        .map((key) => [key, canonicalize(value[key])]),
    );
  }
  return value;
}

function sha256(value) {
  return createHash('sha256').update(value).digest('hex');
}

export function buildOperationCacheKey({
  query,
  operationName = '',
  variables = {},
  userId = 'anonymous',
  tenant = 'public',
  locale = 'en',
  dataVersion = 1,
  includeIdentity = true,
}) {
  const material = canonicalize({
    locale: includeIdentity ? locale : undefined,
    operationName,
    query: canonicalizeQueryDocument(query),
    tenant: includeIdentity ? tenant : undefined,
    userId: includeIdentity ? userId : undefined,
    variables,
  });
  return `op:v${dataVersion}:${sha256(JSON.stringify(material))}`;
}

export function buildCatalogCacheKey({ strategy, locale, first, dataVersion = 1 }) {
  const version = strategy === 'versioned' ? `:v${dataVersion}` : '';
  return `catalog:${strategy}${version}:${locale}:${first}`;
}
