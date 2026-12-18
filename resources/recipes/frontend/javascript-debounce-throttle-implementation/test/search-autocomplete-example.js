const assert = require('node:assert/strict');

const { createAutocomplete } = require('../examples/search-autocomplete');

class FakeInput {
    constructor() {
        this.listeners = new Map();
    }

    addEventListener(type, listener) {
        this.listeners.set(type, listener);
    }

    removeEventListener(type, listener) {
        if (this.listeners.get(type) === listener) {
            this.listeners.delete(type);
        }
    }

    emit(value) {
        this.listeners.get('input')({ target: { value } });
    }
}

function delay(milliseconds) {
    return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

async function main() {
    const input = new FakeInput();
    const requested = [];
    const rendered = [];
    const errors = [];

    const autocomplete = createAutocomplete({
        input,
        wait: 5,
        render: (result) => rendered.push(result),
        onError: (error) => errors.push(error),
        fetchSuggestions: async (query) => {
            requested.push(query);
            return `${query}-result`;
        },
    });

    input.emit('a');
    input.emit('ab');
    await delay(20);

    assert.deepEqual(requested, ['ab']);
    assert.deepEqual(rendered, ['ab-result']);
    assert.deepEqual(errors, []);

    input.emit('abc');
    autocomplete.flush();
    await delay(20);
    assert.deepEqual(requested, ['ab', 'abc']);

    autocomplete.destroy();
    assert.equal(input.listeners.has('input'), false);

    const slowInput = new FakeInput();
    const slowRequested = [];
    const slowRendered = [];
    const slowSignals = [];
    let resolveSlow;
    const slowAutocomplete = createAutocomplete({
        input: slowInput,
        wait: 5,
        render: (result) => slowRendered.push(result),
        onError: () => {},
        fetchSuggestions: (query, signal) => {
            slowRequested.push(query);
            slowSignals.push(signal);
            return new Promise((resolve) => {
                resolveSlow = resolve;
            });
        },
    });

    slowInput.emit('x');
    slowAutocomplete.flush();
    assert.deepEqual(slowRequested, ['x']);

    slowAutocomplete.destroy();
    assert.equal(slowSignals[0].aborted, true);
    resolveSlow('x-result');
    await delay(20);
    assert.deepEqual(slowRendered, []);

    console.log('search autocomplete example: ok');
}

main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
