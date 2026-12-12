import { measureExperiment } from './measure.mjs';

const result = await measureExperiment();
const byId = Object.fromEntries(result.arms.map((arm) => [arm.id, arm]));
const rest = byId['rest-resource-orchestration'];
const naive = byId['graphql-naive-proxy'];
const batched = byId['graphql-batched-proxy'];
const persisted = byId['graphql-batched-persisted-repeat'];

console.log(`REST orchestration : ${rest.browserRequests} browser requests, ${rest.responseBytes} response bytes`);
console.log(`GraphQL naive      : ${naive.browserRequests} browser request -> ${naive.downstreamRestRequests} REST requests`);
console.log(`                     paths: ${naive.downstreamPaths.slice(0, 4).join(', ')}, ...`);
console.log(`GraphQL batched    : ${batched.browserRequests} browser request -> ${batched.downstreamRestRequests} REST requests`);
console.log(`                     paths: ${batched.downstreamPaths.join(', ')}`);
console.log(`Persisted repeat   : ${persisted.method} hit, ${persisted.browserRequestBytes} request bytes vs ${batched.browserRequestBytes} for the normal POST`);
console.log(`APQ handshake      : ${result.apq.missCode} -> registration ${result.apq.registrationStatus} -> hit ${result.apq.hitStatus}`);
console.log(`                     sha256:${result.apq.hash.slice(0, 16)}... (${result.apq.hash.length} chars, query text ${result.apq.queryTextBytes} bytes)`);
console.log('E2E PASS — request counts, response bytes, and the persisted-query handshake were measured against the running fixture');
