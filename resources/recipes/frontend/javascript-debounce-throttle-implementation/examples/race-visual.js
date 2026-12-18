// Paced live demo of the async-ordering experiment, meant for terminal watching
// and for the recording published on the debounce/throttle recipe page. The
// guarded panel uses the real createLatestOnlyQuery from src/latest-only-query.js
// and both panels share the resolution order pinned in evidence/async-ordering.json:
// the newer "ab" search resolves before the older "a".
//
// Timing disclosure: the latencies are fixed and far slower than the versioned
// harness so a human can read the render lines. The fake transport deliberately
// ignores AbortSignal — like many real operations — so the sequence check is
// what actually discards the stale response.
const { createLatestOnlyQuery } = require('../src/latest-only-query');

const STRINGS = {
    en: {
        title: 'two overlapping searches — the newer "ab" resolves first',
        sendA: 'send query "a"',
        sendAb: 'send query "ab"',
        keystroke: 'the user typed one more character',
        arrivesAb: 'response "ab" arrives',
        arrivesA: 'response "a" arrives',
        unguarded: 'unguarded render:  ',
        latestOnly: 'latest-only render:',
        staleOverwrite: '<- stale overwrite',
        dropped: '<- stale response dropped',
        finalUnguarded: 'unguarded final render:  ',
        finalLatestOnly: 'latest-only final render:',
    },
    es: {
        title: 'dos búsquedas solapadas — la más nueva, "ab", resuelve primero',
        sendA: 'envío de query "a"',
        sendAb: 'envío de query "ab"',
        keystroke: 'el usuario tecleó un carácter más',
        arrivesAb: 'llega la respuesta "ab"',
        arrivesA: 'llega la respuesta "a"',
        unguarded: 'render sin guarda:   ',
        latestOnly: 'render latest-only:',
        staleOverwrite: '<- sobrescritura stale',
        dropped: '<- respuesta stale descartada',
        finalUnguarded: 'render final sin guarda:   ',
        finalLatestOnly: 'render final latest-only:',
    },
};

function readArg(name, fallback) {
    const prefix = `--${name}=`;
    const inline = process.argv.find((arg) => arg.startsWith(prefix));
    if (inline) {
        return inline.slice(prefix.length);
    }
    const index = process.argv.indexOf(`--${name}`);
    if (index !== -1 && process.argv[index + 1]) {
        return process.argv[index + 1];
    }
    return fallback;
}

function sleep(ms) {
    return new Promise((resolve) => {
        setTimeout(resolve, ms);
    });
}

const LATENCY = { a: 2400, ab: 1000 };
const SECOND_QUERY_DELAY = 700;

// One shared transport for both panels: same network, same responses — only the
// consumption policy differs. Arrival lines are logged once per query even
// though each panel awaits its own promise.
function createFakeTransport(log) {
    const logged = new Set();

    function execute(query) {
        return new Promise((resolve) => {
            setTimeout(() => {
                if (!logged.has(query)) {
                    logged.add(query);
                    log(query === 'ab' ? 'arrivesAb' : 'arrivesA');
                }
                resolve(`${query}-result`);
            }, LATENCY[query]);
        });
    }
    return { execute };
}

async function main() {
    const lang = readArg('lang', 'en');
    const t = STRINGS[lang] || STRINGS.en;
    const start = Date.now();

    function stamp() {
        return `+${String(Date.now() - start).padStart(4)} ms`;
    }

    console.log(t.title);
    console.log('');
    await sleep(900);

    function record(key) {
        console.log(`${stamp()}  ${t[key]}`);
    }

    const transport = createFakeTransport(record);
    const queryLatest = createLatestOnlyQuery(transport.execute);
    const unguardedRenders = [];
    const guardedRenders = [];

    function unguarded(query) {
        return transport.execute(query).then((result) => {
            unguardedRenders.push(result);
            console.log(`           ${t.unguarded}${result}`);
        });
    }

    async function guarded(query) {
        const outcome = await queryLatest(query);
        if (outcome.state === 'current') {
            guardedRenders.push(outcome.result);
            console.log(`           ${t.latestOnly} ${outcome.result}`);
        } else {
            console.log(`           ${t.latestOnly} ${guardedRenders.at(-1)}  ${t.dropped}`);
        }
    }

    record('sendA');
    const firstUnguarded = unguarded('a');
    const firstGuarded = guarded('a');
    await sleep(SECOND_QUERY_DELAY);

    record('sendAb');
    console.log(`           ${t.keystroke}`);
    const secondUnguarded = unguarded('ab');
    const secondGuarded = guarded('ab');

    await Promise.all([firstUnguarded, secondUnguarded, firstGuarded, secondGuarded]);
    await sleep(600);

    console.log('');
    console.log(`${t.finalUnguarded}${unguardedRenders.at(-1)}   ${t.staleOverwrite}`);
    console.log(`${t.finalLatestOnly} ${guardedRenders.at(-1)}`);
    await sleep(400);
}

main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
