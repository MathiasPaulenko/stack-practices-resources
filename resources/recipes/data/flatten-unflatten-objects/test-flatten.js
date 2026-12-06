const assert = require('node:assert/strict');
const fs = require('node:fs');
const { flatten, unflatten } = require('./flatten.js');

function materialize(testCase) {
  const spec = testCase.input_spec;
  if (!spec) return structuredClone(testCase.input);

  if (spec.kind === 'chain') {
    let value = spec.leaf;
    for (let level = spec.depth; level >= 1; level -= 1) {
      value = { [`level${level}`]: value };
    }
    return value;
  }

  if (spec.kind === 'circular') {
    const value = { name: 'cycle' };
    value.self = value;
    return value;
  }

  throw new Error(`unknown input spec: ${spec.kind}`);
}

const corpus = JSON.parse(fs.readFileSync(`${__dirname}/conformance-corpus.json`, 'utf8'));

for (const testCase of corpus.cases) {
  if (testCase.operation === 'round_trip') {
    const source = materialize(testCase);
    if (testCase.expected === 'lossless') {
      assert.deepEqual(unflatten(flatten(source)), source, testCase.id);
    } else if (testCase.expected === 'error') {
      assert.throws(() => flatten(source), undefined, testCase.id);
    }
  } else if (testCase.operation === 'unflatten' && testCase.expected === 'error') {
    assert.throws(() => unflatten(structuredClone(testCase.flat_input)), undefined, testCase.id);
  }
}

console.log(`ok - ${corpus.cases.length} conformance cases follow the contract`);
