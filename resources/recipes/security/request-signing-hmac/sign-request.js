#!/usr/bin/env node
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
import { canonicalString, headersFor, sign, verify } from './hmac-core.js';

function decode64(value) {
  return Buffer.from(value, 'base64');
}

function conformance(file) {
  const rows = [];
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    if (!line || line.startsWith('#')) continue;
    const [id, secret64, method, path64, query64, timestamp, body64, canonical64, signature] = line.split('\t');
    const secret = decode64(secret64).toString('utf8');
    const path = decode64(path64).toString('utf8');
    const query = decode64(query64).toString('utf8');
    const body = decode64(body64);
    const canonical = decode64(canonical64).toString('utf8');
    const gotCanonical = canonicalString(method, path, query, timestamp, body);
    const gotSignature = sign(secret, method, path, query, timestamp, body);
    rows.push({
      id,
      canonical: gotCanonical,
      canonicalMatches: gotCanonical === canonical,
      signature: gotSignature,
      signatureMatches: gotSignature === signature,
      verify: verify(secret, method, path, query, timestamp, body, signature, new Date(timestamp)),
    });
  }
  console.log(JSON.stringify(rows));
}

function edgeCases(file) {
  const rows = [];
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    if (!line || line.startsWith('#')) continue;
    const [id, secret64, method, path64, query64, timestamp, now, body64, signature, expectedText] = line.split('\t');
    const secret = decode64(secret64).toString('utf8');
    const path = decode64(path64).toString('utf8');
    const query = decode64(query64).toString('utf8');
    const body = decode64(body64);
    const expected = expectedText === 'true';
    let actual = false;
    let threw = false;
    try {
      actual = verify(secret, method, path, query, timestamp, body, signature, new Date(now));
    } catch {
      threw = true;
    }
    rows.push({
      id,
      expected,
      actual,
      threw,
      pass: !threw && actual === expected,
    });
  }
  console.log(JSON.stringify(rows));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (process.argv[2] === '--conformance') {
    conformance(process.argv[3]);
  } else if (process.argv[2] === '--edge-cases') {
    edgeCases(process.argv[3]);
  } else {
    const body = Buffer.from('{"item":"book","qty":1}', 'utf8');
    const headers = headersFor('test-secret', 'POST', '/api/orders', 'b=two%20words&a=1&a=2', body, '2025-01-02T03:04:05Z');
    console.log(headers);
    console.log(verify('test-secret', 'POST', '/api/orders', 'a=2&a=1&b=two%20words', headers['X-Request-Timestamp'], body, headers['X-Request-Signature'], new Date(headers['X-Request-Timestamp'])));
  }
}
