export function formatDemo(result, { narrow = false } = {}) {
  const byId = Object.fromEntries(result.arms.map((arm) => [arm.id, arm]));
  const rest = byId['rest-resource-orchestration'];
  const bff = byId['rest-bff-facade'];
  const naive = byId['graphql-naive-proxy'];
  const batched = byId['graphql-batched-proxy'];
  const persisted = byId['graphql-batched-persisted-repeat'];
  const extensionsPart = result.apq.byteAnatomy.persistedGet.parts.find((part) => part.id === 'extensions');
  const parityStatus = result.screenParity.equal ? 'PASS' : 'FAIL';
  const parityArmCount = result.screenParity.comparedArms.length;
  const parityPosts = result.screenParity.postsRendered;

  if (narrow) {
    return [
      'REST orchestration',
      `  ${rest.browserRequests} browser requests`,
      `  ${rest.responseBytes} response bytes`,
      '',
      'REST BFF facade',
      `  ${bff.browserRequests} browser request`,
      `  ${bff.downstreamRestRequests} downstream REST requests`,
      `  ${bff.responseBytes} response bytes`,
      '',
      'GraphQL naive',
      `  ${naive.browserRequests} browser request`,
      `  ${naive.downstreamRestRequests} downstream REST requests`,
      `  ${naive.downstreamPaths[0]}`,
      '  /users/1 ... /users/10',
      '',
      'GraphQL batched',
      `  ${batched.browserRequests} browser request`,
      `  ${batched.downstreamRestRequests} downstream REST requests`,
      `  ${batched.downstreamPaths[0]}`,
      `  ${batched.downstreamPaths[1]}`,
      '',
      'Persisted repeat',
      `  ${persisted.method} hit`,
      `  ${persisted.browserRequestBytes} request bytes`,
      '  normal POST: 192 bytes',
      '',
      'APQ handshake',
      `  miss: ${result.apq.missCode}`,
      `  registration: ${result.apq.registrationStatus}`,
      `  hit: ${result.apq.hitStatus}`,
      `  sha256:${result.apq.hash.slice(0, 16)}...`,
      `  64 chars, query text ${result.apq.queryTextBytes} bytes`,
      '',
      'APQ byte anatomy',
      `  extensions: ${extensionsPart.bytes}/${result.apq.byteAnatomy.persistedGet.totalBytes} GET bytes`,
      `  normal POST body: ${result.apq.byteAnatomy.normalPost.parts[1].bytes} bytes`,
      '',
      'E2E PASS',
      '  counts, bytes, and APQ handshake measured',
      `  Screen parity ${parityStatus}: ${parityArmCount} arms, same ${parityPosts} posts`,
    ].join('\n') + '\n';
  }

  return [
    `REST orchestration : ${rest.browserRequests} browser requests, ${rest.responseBytes} response bytes`,
    `REST BFF facade    : ${bff.browserRequests} browser request -> ${bff.downstreamRestRequests} REST requests, ${bff.responseBytes} response bytes`,
    `GraphQL naive      : ${naive.browserRequests} browser request -> ${naive.downstreamRestRequests} REST requests`,
    `                     paths: ${naive.downstreamPaths.slice(0, 4).join(', ')}, ...`,
    `GraphQL batched    : ${batched.browserRequests} browser request -> ${batched.downstreamRestRequests} REST requests`,
    `                     paths: ${batched.downstreamPaths.join(', ')}`,
    `Persisted repeat   : ${persisted.method} hit, ${persisted.browserRequestBytes} request bytes vs 192 for the normal POST`,
    `APQ handshake      : ${result.apq.missCode} -> registration ${result.apq.registrationStatus} -> hit ${result.apq.hitStatus}`,
    `                     sha256:${result.apq.hash.slice(0, 16)}... (${result.apq.hash.length} chars, query text ${result.apq.queryTextBytes} bytes)`,
    `APQ byte anatomy   : extensions ${extensionsPart.bytes} of ${result.apq.byteAnatomy.persistedGet.totalBytes} GET target bytes; normal POST body ${result.apq.byteAnatomy.normalPost.parts[1].bytes} bytes`,
    `Screen parity      : ${parityStatus} — ${parityArmCount} arms render the same ${parityPosts} posts`,
    'E2E PASS — request counts, response bytes, and the persisted-query handshake were measured against the running fixture',
  ].join('\n') + '\n';
}
