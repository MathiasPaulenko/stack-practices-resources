function variablesKey(variables) {
  return JSON.stringify(variables);
}

function requestPath(url) {
  const parsed = new URL(url);
  return `${parsed.pathname}${parsed.search}`;
}

function pickTranscriptRequests(requests) {
  const coldGet = requests.find((request) => request.edgeCache === 'MISS');
  if (!coldGet) {
    throw new Error('No cold edge MISS request was measured');
  }
  const repeatGet = requests.find((request) => (
    request !== coldGet
    && request.edgeCache === 'HIT'
    && variablesKey(request.variables) === variablesKey(coldGet.variables)
  ));
  if (!repeatGet) {
    throw new Error('No repeated edge HIT request was measured for the cold URL');
  }
  return { coldGet, repeatGet };
}

export function buildEdgeTranscript({ measuredAt, arm, viewerPost }) {
  const { coldGet, repeatGet } = pickTranscriptRequests(arm.requests);
  return {
    measuredAt,
    coldGet,
    repeatGet,
    viewerPost,
  };
}

function edgeCacheLabel(request) {
  if (request.edgeCache) {
    return request.edgeCache;
  }
  return request.edgeCacheHeaderPresent ? 'present-empty' : 'absent';
}

function renderRequestLines(label, request) {
  return [
    `# ${label}`,
    `${request.method ?? 'GET'} ${requestPath(request.url)}`,
    `HTTP ${request.status}`,
    `cache-control: ${request.cacheControl || 'absent'}`,
    `vary: ${request.vary || 'absent'}`,
    `x-graphql-edge-cache: ${edgeCacheLabel(request)}`,
    `origin DB queries attributed to this request: ${request.dbQueries}`,
  ];
}

export function renderEdgeTranscript(transcript) {
  const variables = transcript.coldGet.variables;
  const sections = [
    `# GraphQL edge HTTP transcript · measured ${transcript.measuredAt}`,
    renderRequestLines(`persisted-query GET, first=${variables.first} locale=${variables.locale}, cold edge`, transcript.coldGet).join('\n'),
    renderRequestLines('same persisted-query URL repeated', transcript.repeatGet).join('\n'),
    [
      '# credentialed viewer POST through the same edge',
      'POST /',
      `HTTP ${transcript.viewerPost.status}`,
      `cache-control: ${transcript.viewerPost.cacheControl || 'absent'}`,
      `vary: ${transcript.viewerPost.vary || 'absent'}`,
      `x-graphql-edge-cache: ${edgeCacheLabel(transcript.viewerPost)}`,
    ].join('\n'),
  ];
  return `${sections.join('\n\n')}\n`;
}
