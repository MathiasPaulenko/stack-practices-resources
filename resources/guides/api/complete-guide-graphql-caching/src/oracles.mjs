function arm(matrix, id) {
  return matrix.arms.find((candidate) => candidate.id === id);
}

function strategy(invalidation, id) {
  return invalidation.strategies.find((candidate) => candidate.id === id);
}

function check(id, passed, detail) {
  return { id, passed, detail };
}

export function evaluateEvidence({ matrix, edgeTranscript, invalidation, stampede, keyspace, security }) {
  const noCache = arm(matrix, 'no-cache');
  const dataloader = arm(matrix, 'dataloader');
  const redis = arm(matrix, 'redis');
  const edge = arm(matrix, 'edge-apq');
  const ttl = strategy(invalidation, 'ttl');
  const event = strategy(invalidation, 'event');
  const versioned = strategy(invalidation, 'versioned');

  return [
    check(
      'matrix-amplification',
      noCache?.dbQueries === 62
        && dataloader?.dbQueries === 24
        && redis?.dbQueries === 5
        && matrix.arms.every((candidate) => candidate.cacheKeyVariants === 4)
        && matrix.arms.every((candidate) => candidate.errors.length === 0),
      `expected DB query counts 62/24/5 with four variants, got ${noCache?.dbQueries}/${dataloader?.dbQueries}/${redis?.dbQueries} and variants ${matrix.arms.map((candidate) => candidate.cacheKeyVariants).join('/')}`, 
    ),
    check(
      'matrix-edge-transport',
      edge?.transportCache?.hit >= 8 && edge?.errors?.length === 0,
      `expected at least 8 edge hits, got ${edge?.transportCache?.hit}`,
    ),
    check(
      'edge-http-transcript',
      edgeTranscript?.coldGet?.status === 200
        && edgeTranscript?.coldGet?.cacheControl === 'max-age=2, public'
        && edgeTranscript?.coldGet?.edgeCache === 'MISS'
        && edgeTranscript?.coldGet?.dbQueries === 2
        && edgeTranscript?.coldGet?.errors?.length === 0
        && edgeTranscript?.repeatGet?.status === 200
        && edgeTranscript?.repeatGet?.cacheControl === 'max-age=2, public'
        && edgeTranscript?.repeatGet?.edgeCache === 'HIT'
        && edgeTranscript?.repeatGet?.dbQueries === 0
        && edgeTranscript?.repeatGet?.errors?.length === 0
        && edgeTranscript?.repeatGet?.url === edgeTranscript?.coldGet?.url
        && edgeTranscript?.viewerPost?.status === 200
        && edgeTranscript?.viewerPost?.cacheControl === 'no-store'
        && edgeTranscript?.viewerPost?.vary === 'Authorization'
        && edgeTranscript?.viewerPost?.edgeCache === ''
        && edgeTranscript?.viewerPost?.edgeCacheHeaderPresent === false,
      `expected public GET MISS/HIT with 2/0 DB queries and viewer no-store+Vary, got ${edgeTranscript?.coldGet?.edgeCache}/${edgeTranscript?.repeatGet?.edgeCache}/${edgeTranscript?.viewerPost?.cacheControl}`,
    ),
    check(
      'invalidation-strategies',
      invalidation.errors.length === 0
        && ttl?.summary.server.freshAtMs >= 1800
        && ttl?.summary.edge.freshAtMs >= 1800
        && event?.summary.server.freshAtMs <= 150
        && versioned?.summary.server.freshAtMs <= 150
        && event?.summary.edge.freshAtMs >= 1800
        && versioned?.summary.edge.freshAtMs >= 1800,
      `server freshAt ttl/event/versioned: ${ttl?.summary.server.freshAtMs}/${event?.summary.server.freshAtMs}/${versioned?.summary.server.freshAtMs}; edge event/versioned: ${event?.summary.edge.freshAtMs}/${versioned?.summary.edge.freshAtMs}`,
    ),
    check(
      'stampede-collapse',
      stampede?.dbQueriesDelta === 2
        && stampede?.transportCache?.miss === 1
        && stampede?.transportCache?.hit === 11
        && stampede?.errors?.length === 0,
      `expected 1 MISS + 11 HIT and 2 origin DB queries, got ${stampede?.transportCache?.miss}/${stampede?.transportCache?.hit}/${stampede?.dbQueriesDelta}`,
    ),
    check(
      'keyspace-cardinality',
      keyspace?.counts?.operationResult === 4
        && keyspace?.counts?.categoryEntity === 5
        && keyspace?.counts?.total === 9,
      `expected keyspace split 4 operation + 5 category entity = 9, got ${keyspace?.counts?.operationResult}/${keyspace?.counts?.categoryEntity}/${keyspace?.counts?.total}`,
    ),
    check(
      'security-isolation',
      security.vulnerable.crossUserLeak === true
        && security.vulnerable.keys.length === 1
        && security.correct.correctedIsolation === true
        && security.correct.keys.length === 2,
      `vulnerable keys=${security.vulnerable.keys.length}, corrected keys=${security.correct.keys.length}`,
    ),
  ];
}
