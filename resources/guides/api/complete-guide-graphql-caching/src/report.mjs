export function matrixToCsv(matrix) {
  const rows = [
    'arm,db_queries,origin_free_responses,cache_key_variants,p50_ms,p95_ms,edge_hits,edge_misses,edge_expired',
    ...matrix.arms.map((arm) => [
      arm.id,
      arm.dbQueries,
      arm.originFreeResponses,
      arm.cacheKeyVariants,
      arm.latencyMs.p50,
      arm.latencyMs.p95,
      arm.transportCache?.hit ?? '',
      arm.transportCache?.miss ?? '',
      arm.transportCache?.expired ?? '',
    ].join(',')),
  ];
  return `${rows.join('\n')}\n`;
}

export function invalidationToCsv(invalidation) {
  const rows = ['strategy,elapsed_ms,layer,price,fresh,edge_cache'];
  for (const strategy of invalidation.strategies) {
    for (const sample of strategy.samples) {
      for (const layer of ['server', 'edge']) {
        const value = sample[layer];
        rows.push([
          strategy.id,
          sample.elapsedMs,
          layer,
          value.price,
          value.fresh,
          value.edgeCache ?? '',
        ].join(','));
      }
    }
  }
  return `${rows.join('\n')}\n`;
}

export function requestLogToCsv(matrix) {
  const rows = ['arm,request_index,locale,first,status,latency_ms,db_queries,edge_cache'];
  for (const arm of matrix.arms) {
    arm.requests.forEach((request, index) => {
      rows.push([
        arm.id,
        index + 1,
        request.variables.locale,
        request.variables.first,
        request.status,
        request.latencyMs,
        request.dbQueries,
        request.edgeCache ?? '',
      ].join(','));
    });
  }
  return `${rows.join('\n')}\n`;
}
