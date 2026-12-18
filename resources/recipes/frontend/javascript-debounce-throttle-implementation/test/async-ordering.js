const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const { createLatestOnlyQuery } = require('../src/latest-only-query');

const OUTPUT_PATH = path.join(__dirname, '..', 'evidence', 'async-ordering.json');

function createControlledSearch() {
    const pending = new Map();

    function execute(query) {
        let resolvePromise;
        const promise = new Promise((resolve) => {
            resolvePromise = resolve;
        });
        pending.set(query, { promise, resolvePromise });
        return promise;
    }

    function resolve(query) {
        pending.get(query).resolvePromise(`${query}-result`);
    }

    return { execute, resolve };
}

function flushMicrotasks() {
    return new Promise((resolve) => setImmediate(resolve));
}

async function runUnguarded() {
    const search = createControlledSearch();
    const rendered = [];

    const first = search.execute('a').then((result) => rendered.push(result));
    const second = search.execute('ab').then((result) => rendered.push(result));

    search.resolve('ab');
    await flushMicrotasks();
    search.resolve('a');
    await flushMicrotasks();
    await Promise.all([first, second]);

    return {
        rendered,
        finalRender: rendered.at(-1),
    };
}

async function runLatestOnly() {
    const search = createControlledSearch();
    const queryLatest = createLatestOnlyQuery(search.execute);
    const rendered = [];

    async function run(query) {
        const outcome = await queryLatest(query);
        if (outcome.state === 'current') {
            rendered.push(outcome.result);
        }
        return { query, state: outcome.state };
    }

    const first = run('a');
    const second = run('ab');

    search.resolve('ab');
    await flushMicrotasks();
    search.resolve('a');
    await flushMicrotasks();

    const states = await Promise.all([first, second]);
    return {
        states,
        rendered,
        finalRender: rendered.at(-1),
    };
}

async function main() {
    const unguarded = await runUnguarded();
    const latestOnly = await runLatestOnly();

    assert.deepEqual(unguarded.rendered, ['ab-result', 'a-result']);
    assert.equal(unguarded.finalRender, 'a-result');
    assert.deepEqual(latestOnly.states, [
        { query: 'a', state: 'stale' },
        { query: 'ab', state: 'current' },
    ]);
    assert.deepEqual(latestOnly.rendered, ['ab-result']);
    assert.equal(latestOnly.finalRender, 'ab-result');

    const report = {
        artifact: 'src/latest-only-query.js',
        scenario: "two overlapping searches resolve in reverse order: 'ab' before the older 'a'",
        resolutionOrder: ['ab', 'a'],
        unguarded,
        latestOnly,
    };
    fs.writeFileSync(OUTPUT_PATH, `${JSON.stringify(report, null, 2)}\n`);

    console.log(`unguarded final render: ${unguarded.finalRender}`);
    console.log(`latest-only final render: ${latestOnly.finalRender}`);
    console.log(`evidence written to ${path.relative(process.cwd(), OUTPUT_PATH)}`);
}

main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
