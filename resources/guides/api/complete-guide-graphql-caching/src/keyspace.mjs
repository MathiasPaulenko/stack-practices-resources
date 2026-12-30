export async function scanRedisKeys(client, pattern = 'catalog:*') {
  const keys = [];
  for await (const batch of client.scanIterator({ MATCH: pattern, COUNT: 100 })) {
    keys.push(...(Array.isArray(batch) ? batch : [batch]));
  }
  return keys;
}

export function summarizeRedisKeyspace(keys, measuredAt) {
  const sortedKeys = [...new Set(keys)].sort();
  const categoryEntityKeys = sortedKeys.filter((key) => key.startsWith('catalog:entity:category:'));
  const operationResultKeys = sortedKeys.filter((key) => key.startsWith('catalog:') && !key.startsWith('catalog:entity:'));

  return {
    measuredAt,
    source: 'Redis SCAN catalog:* immediately after the edge workload',
    keys: sortedKeys,
    counts: {
      operationResult: operationResultKeys.length,
      categoryEntity: categoryEntityKeys.length,
      total: sortedKeys.length,
    },
  };
}
