// Run the shared conformance corpus with the JavaScript implementations.

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { flatten: referenceFlatten, unflatten: referenceUnflatten } = require('./flatten.js');
const flatPackage = require('flat');

const baseDir = __dirname;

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

function deepEqual(left, right) {
  try {
    assert.deepStrictEqual(left, right);
    return true;
  } catch {
    return false;
  }
}

function errorResult(error) {
  return {
    outcome: 'error',
    match: null,
    detail: `${error.constructor.name}: ${String(error.message).slice(0, 140)}`,
  };
}

function evaluateRoundTrip(flattenFunction, unflattenFunction, source) {
  try {
    const flattened = flattenFunction(source);
    const restored = unflattenFunction(flattened);
    const outcome = deepEqual(restored, source) ? 'lossless' : 'changed';
    const result = { outcome, match: null };
    if (outcome === 'changed') result.detail = 'round-trip completed but the structure changed';
    return result;
  } catch (error) {
    return errorResult(error);
  }
}

function evaluateUnflatten(unflattenFunction, flatInput) {
  try {
    unflattenFunction(structuredClone(flatInput));
  } catch (error) {
    return errorResult(error);
  }
  return { outcome: 'accepted', match: null, detail: 'invalid input was accepted without an error' };
}

function run() {
  const corpus = JSON.parse(fs.readFileSync(path.join(baseDir, 'conformance-corpus.json'), 'utf8'));
  const implementations = {
    javascript_reference: [referenceFlatten, referenceUnflatten],
    flat_js: [
      (value) => flatPackage.flatten(value),
      (value) => flatPackage.unflatten(value),
    ],
  };

  const cases = corpus.cases.map((testCase) => {
    const results = {};
    for (const [name, [flattenFunction, unflattenFunction]] of Object.entries(implementations)) {
      const result = testCase.operation === 'round_trip'
        ? evaluateRoundTrip(flattenFunction, unflattenFunction, materialize(testCase))
        : evaluateUnflatten(unflattenFunction, testCase.flat_input);
      result.match = result.outcome === testCase.expected;
      results[name] = result;
    }

    return {
      id: testCase.id,
      operation: testCase.operation,
      expected: testCase.expected,
      results,
    };
  });

  const flatVersion = JSON.parse(fs.readFileSync(path.join(baseDir, 'node_modules', 'flat', 'package.json'), 'utf8')).version;
  return {
    generated_at: new Date().toISOString(),
    runtime: {
      node: process.version.replace(/^v/, ''),
      flat: flatVersion,
    },
    cases,
  };
}

const output = run();
const outputPath = path.join(baseDir, 'results-javascript.json');
fs.writeFileSync(outputPath, `${JSON.stringify(output, null, 2)}\n`);
const results = output.cases.flatMap((testCase) => Object.values(testCase.results));
const matches = results.filter((result) => result.match).length;
console.log(`javascript corpus: ${matches}/${results.length} implementation results match the contract`);
console.log(`wrote ${path.basename(outputPath)}`);
