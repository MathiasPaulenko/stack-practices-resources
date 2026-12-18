const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { mock } = require('node:test');

const { debounce } = require('../src/debounce');
const { throttle } = require('../src/throttle');

const OUTPUT_PATH = path.join(__dirname, '..', 'evidence', 'behavior-matrix.json');

function startClock() {
    mock.timers.reset();
    mock.timers.enable({ apis: ['setTimeout', 'Date'], now: 0 });
}

function stopClock() {
    mock.timers.reset();
}

function advanceTo(targetTime) {
    while (Date.now() < targetTime) {
        mock.timers.tick(1);
    }
}

function calls(atValues) {
    return atValues.map(([at, value]) => ({ type: 'call', at, value }));
}

function runScenario(createWrapper, actions, endAt) {
    startClock();
    const invocations = [];
    const wrapped = createWrapper((value) => {
        invocations.push({ value, at: Date.now() });
    });

    for (const action of actions) {
        advanceTo(action.at);
        if (action.type === 'call') wrapped(action.value);
        if (action.type === 'cancel') wrapped.cancel();
        if (action.type === 'flush') wrapped.flush();
    }

    advanceTo(endAt);
    stopClock();
    return invocations;
}

// 45 ms spacing keeps the stream free of timer/call ties: throttle trailing
// invocations land on multiples of the 100 ms window and lcm(45, 100) = 900,
// beyond the end of the stream. Depending on a tie would contradict the very
// ordering noise the matrix warns against.
function continuousInputCalls() {
    const actions = [];
    for (let index = 0; index <= 10; index += 1) {
        actions.push({ type: 'call', at: index * 45, value: `x${index}` });
    }
    return actions;
}

function runReceiverCase(debounceOptions) {
    startClock();
    const invocations = [];
    const target = {
        label: 'editor',
        save: undefined,
    };
    target.save = debounce(function save(value) {
        invocations.push({ value: `${this.label}:${value}`, at: Date.now() });
    }, 100, debounceOptions);

    advanceTo(0);
    target.save('draft');
    advanceTo(150);
    stopClock();
    return invocations;
}

const cases = [
    {
        id: 'debounce-trailing-burst',
        unit: 'debounce',
        setup: 'wait 100 ms; trailing edge; calls at 0, 40 and 80 ms',
        expected: [{ value: 'c', at: 180 }],
    },
    {
        id: 'debounce-leading-trailing-single',
        unit: 'debounce',
        setup: 'wait 100 ms; both edges; one call at 0 ms',
        expected: [{ value: 'a', at: 0 }],
    },
    {
        id: 'debounce-leading-trailing-burst',
        unit: 'debounce',
        setup: 'wait 100 ms; both edges; calls at 0, 40 and 80 ms',
        expected: [
            { value: 'a', at: 0 },
            { value: 'c', at: 180 },
        ],
    },
    {
        id: 'debounce-cancel',
        unit: 'debounce',
        setup: 'wait 100 ms; call at 0 ms; cancel at 40 ms',
        expected: [],
    },
    {
        id: 'debounce-flush',
        unit: 'debounce',
        setup: 'wait 100 ms; call at 0 ms; flush at 40 ms',
        expected: [{ value: 'a', at: 40 }],
    },
    {
        id: 'debounce-flush-empty',
        unit: 'debounce',
        setup: 'wait 100 ms; flush with no pending call',
        expected: [],
    },
    {
        id: 'debounce-continuous-stream',
        unit: 'debounce',
        setup: 'wait 100 ms; one call every 45 ms from 0 through 450 ms',
        expected: [{ value: 'x10', at: 550 }],
    },
    {
        id: 'debounce-preserves-receiver',
        unit: 'debounce',
        setup: 'method call on an object; trailing edge',
        expected: [{ value: 'editor:draft', at: 100 }],
    },
    {
        id: 'debounce-preserves-receiver-leading',
        unit: 'debounce',
        setup: 'method call on an object; leading edge only',
        expected: [{ value: 'editor:draft', at: 0 }],
    },
    {
        id: 'debounce-expiry-boundary',
        unit: 'debounce',
        setup: 'wait 100 ms; first call at 0 ms; second call exactly when the first timer expires',
        expected: [
            { value: 'a', at: 100 },
            { value: 'b', at: 200 },
        ],
    },
    {
        id: 'throttle-leading-trailing',
        unit: 'throttle',
        setup: 'wait 100 ms; both edges; calls at 0, 20, 40, 110 and 220 ms',
        expected: [
            { value: 'a', at: 0 },
            { value: 'c', at: 100 },
            { value: 'd', at: 200 },
            { value: 'e', at: 300 },
        ],
    },
    {
        id: 'throttle-continuous-stream',
        unit: 'throttle',
        setup: 'wait 100 ms; both edges; one call every 45 ms from 0 through 450 ms',
        expected: [
            { value: 'x0', at: 0 },
            { value: 'x2', at: 100 },
            { value: 'x4', at: 200 },
            { value: 'x6', at: 300 },
            { value: 'x8', at: 400 },
            { value: 'x10', at: 500 },
        ],
    },
    {
        id: 'throttle-leading-only',
        unit: 'throttle',
        setup: 'wait 100 ms; leading edge only; calls at 0, 20, 110 and 220 ms',
        expected: [
            { value: 'a', at: 0 },
            { value: 'd', at: 110 },
            { value: 'e', at: 220 },
        ],
    },
    {
        id: 'throttle-trailing-only',
        unit: 'throttle',
        setup: 'wait 100 ms; trailing edge only; calls at 0 and 20 ms',
        expected: [{ value: 'b', at: 100 }],
    },
    {
        id: 'throttle-flush',
        unit: 'throttle',
        setup: 'wait 100 ms; calls at 0 and 20 ms; flush at 50 ms',
        expected: [
            { value: 'a', at: 0 },
            { value: 'b', at: 50 },
        ],
    },
    {
        id: 'throttle-exact-boundary',
        unit: 'throttle',
        setup: 'wait 100 ms; calls exactly at 0, 100 and 200 ms',
        expected: [
            { value: 'a', at: 0 },
            { value: 'b', at: 100 },
            { value: 'c', at: 200 },
        ],
    },
    {
        id: 'throttle-cancel',
        unit: 'throttle',
        setup: 'wait 100 ms; calls at 0 and 20 ms; cancel at 40 ms',
        expected: [{ value: 'a', at: 0 }],
    },
];

function executeCase(testCase) {
    if (testCase.id === 'debounce-preserves-receiver') {
        return runReceiverCase({ leading: false, trailing: true });
    }

    if (testCase.id === 'debounce-preserves-receiver-leading') {
        return runReceiverCase({ leading: true, trailing: false });
    }

    if (testCase.id === 'debounce-continuous-stream') {
        return runScenario(
            (fn) => debounce(fn, 100),
            continuousInputCalls(),
            650,
        );
    }

    if (testCase.id === 'throttle-continuous-stream') {
        return runScenario(
            (fn) => throttle(fn, 100),
            continuousInputCalls(),
            650,
        );
    }

    if (testCase.unit === 'debounce') {
        const options = { leading: testCase.id.includes('leading'), trailing: true };
        const actionsById = {
            'debounce-trailing-burst': calls([[0, 'a'], [40, 'b'], [80, 'c']]),
            'debounce-leading-trailing-single': calls([[0, 'a']]),
            'debounce-leading-trailing-burst': calls([[0, 'a'], [40, 'b'], [80, 'c']]),
            'debounce-cancel': [
                { type: 'call', at: 0, value: 'a' },
                { type: 'cancel', at: 40 },
            ],
            'debounce-flush': [
                { type: 'call', at: 0, value: 'a' },
                { type: 'flush', at: 40 },
            ],
            'debounce-flush-empty': [{ type: 'flush', at: 0 }],
            'debounce-expiry-boundary': calls([[0, 'a'], [100, 'b']]),
        };
        return runScenario(
            (fn) => debounce(fn, 100, options),
            actionsById[testCase.id],
            350,
        );
    }

    const throttleActions = {
        'throttle-leading-trailing': calls([[0, 'a'], [20, 'b'], [40, 'c'], [110, 'd'], [220, 'e']]),
        'throttle-leading-only': calls([[0, 'a'], [20, 'b'], [110, 'd'], [220, 'e']]),
        'throttle-trailing-only': calls([[0, 'a'], [20, 'b']]),
        'throttle-flush': [
            { type: 'call', at: 0, value: 'a' },
            { type: 'call', at: 20, value: 'b' },
            { type: 'flush', at: 50 },
        ],
        'throttle-cancel': [
            { type: 'call', at: 0, value: 'a' },
            { type: 'call', at: 20, value: 'b' },
            { type: 'cancel', at: 40 },
        ],
        'throttle-exact-boundary': calls([[0, 'a'], [100, 'b'], [200, 'c']]),
    };
    const throttleOptions = {
        leading: testCase.id !== 'throttle-trailing-only',
        trailing: testCase.id !== 'throttle-leading-only',
    };
    return runScenario(
        (fn) => throttle(fn, 100, throttleOptions),
        throttleActions[testCase.id],
        450,
    );
}

function main() {
    const results = cases.map((testCase) => {
        const actual = executeCase(testCase);
        assert.deepEqual(actual, testCase.expected, testCase.id);
        const result = {
            id: testCase.id,
            setup: testCase.setup,
            invocations: actual,
        };
        if (testCase.id.endsWith('continuous-stream')) {
            result.stream = continuousInputCalls().map(({ at, value }) => ({ at, value }));
        }
        return result;
    });

    const report = {
        artifact: ['src/debounce.js', 'src/throttle.js'],
        runner: 'node:test mock timers; virtual time advances in 1 ms steps',
        cases: results,
    };

    fs.writeFileSync(OUTPUT_PATH, `${JSON.stringify(report, null, 2)}\n`);

    for (const result of results) {
        const compact = result.invocations.length === 0
            ? 'none'
            : result.invocations.map(({ value, at }) => `${value}@${at}`).join(', ');
        console.log(`${result.id}: ${compact}`);
    }
    console.log(`evidence written to ${path.relative(process.cwd(), OUTPUT_PATH)}`);
}

main();
