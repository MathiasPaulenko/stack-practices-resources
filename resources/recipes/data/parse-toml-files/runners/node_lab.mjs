import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { parse, stringify } from 'smol-toml';

const resultsDir = 'results';

function json(value) {
  return JSON.stringify(value, (key, item) => {
    if (typeof item === 'bigint') return item.toString();
    return item;
  });
}

function errorPayload(error) {
  return {
    message: String(error.message).split('\n')[0],
    line: error.line ?? null,
    column: error.column ?? null,
  };
}

function parseFixture(fixture) {
  try {
    const data = parse(readFileSync(fixture, 'utf8'));
    const payload = {
      runtime: 'javascript-smol-toml',
      fixture,
      status: 'ok',
      errors: [],
      errorCount: 0,
    };
    if (fixture.endsWith('valid.toml')) {
      payload.selected = {
        title: data.title,
        database: `${data.database.host}:${data.database.port}`,
        servers: data.servers.length,
      };
    }
    if (fixture.endsWith('ownership-trap.toml')) {
      payload.ownership = {
        featuresPath: data.database?.server?.features ? 'database.server.features' : 'missing',
        datesPath: data.servers?.[1]?.started ? 'servers.1' : 'root',
        rootKeys: Object.keys(data).sort(),
        serverKeys: Object.keys(data.servers[1]).sort(),
      };
    }
    if (fixture.endsWith('types.toml')) {
      payload.types = {
        small_int: typeof data.small_int,
        ratio: typeof data.ratio,
        float_integer: typeof data.float_integer,
        release_date: data.release_date?.constructor?.name,
        backup_at: data.backup_at?.constructor?.name,
        created: data.created?.constructor?.name,
      };
      payload.values = JSON.parse(json(data));
    }
    if (fixture.endsWith('big-int.toml')) {
      payload.integer = {
        status: 'exact',
        value: String(data.big_int),
        type: typeof data.big_int,
      };
    }
    if (fixture.endsWith('proto.toml')) {
      payload.proto = {
        status: 'accepted',
        ownProperty: Object.hasOwn(data, '__proto__'),
        value: Object.getOwnPropertyDescriptor(data, '__proto__')?.value ?? null,
      };
    }
    if (fixture.endsWith('dotted-keys.toml')) {
      payload.dotted = {
        replicaHostPath: data.database?.replica?.host === 'replica.internal' ? 'database.replica.host' : 'missing',
        tlsEnabledPath: data.server?.tls?.enabled === true ? 'server.tls.enabled' : 'missing',
      };
    }
    if (fixture.endsWith('literal-strings.toml')) {
      payload.literalStrings = {
        literalPath: data.literal_path,
        escapedPath: data.escaped_path,
        multilineLines: String(data.multiline_literal).split('\n').length,
      };
    }
    if (fixture.endsWith('inline-table-v1-1.toml')) {
      payload.inlineTable = {
        status: 'accepted',
        tlsEnabled: data.server?.tls?.enabled,
        alpnCount: data.server?.tls?.alpn?.length,
      };
    }
    return payload;
  } catch (error) {
    const payload = {
      runtime: 'javascript-smol-toml',
      fixture,
      status: 'parse-error',
      errors: [errorPayload(error)],
      errorCount: 1,
    };
    if (fixture.endsWith('big-int.toml')) {
      payload.integer = { status: 'rejected', reason: payload.errors[0].message };
    }
    return payload;
  }
}

function roundtrip() {
  const source = 'fixtures/commented.toml';
  const target = `${resultsDir}/roundtrip-node-smol-toml.toml`;
  const document = parse(readFileSync(source, 'utf8'));
  document.server.port = 9000;
  const rendered = stringify(document);
  mkdirSync(resultsDir, { recursive: true });
  writeFileSync(target, rendered);
  return {
    runtime: 'javascript-smol-toml',
    operation: 'roundtrip',
    status: 'ok',
    commentsPreserved: rendered.includes('# development port'),
    port: document.server.port,
    output: rendered,
  };
}

mkdirSync(resultsDir, { recursive: true });
const mode = process.argv[2];
let payload;
if (mode === 'parse') payload = parseFixture(process.argv[3]);
else if (mode === 'roundtrip') payload = roundtrip();
else throw new Error(`unknown mode: ${mode}`);
console.log(`RESULT_JSON=${json(payload)}`);
