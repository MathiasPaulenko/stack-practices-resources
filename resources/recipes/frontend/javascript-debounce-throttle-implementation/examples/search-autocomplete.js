const { debounce } = require('../src/debounce');
const { createLatestOnlyQuery } = require('../src/latest-only-query');

function createAutocomplete({ input, render, fetchSuggestions, onError, wait = 250 }) {
    if (!input || typeof input.addEventListener !== 'function') {
        throw new TypeError('createAutocomplete needs an input with addEventListener');
    }
    if (typeof render !== 'function' || typeof fetchSuggestions !== 'function' || typeof onError !== 'function') {
        throw new TypeError('createAutocomplete needs render, fetchSuggestions and onError functions');
    }

    const queryLatest = createLatestOnlyQuery((query, signal) => fetchSuggestions(query, signal));
    const search = debounce(async (query) => {
        try {
            const outcome = await queryLatest(query);
            if (outcome.state === 'current') {
                render(outcome.result);
            }
        } catch (error) {
            onError(error);
        }
    }, wait);

    function handleInput(event) {
        search(event.target.value);
    }

    input.addEventListener('input', handleInput);

    return {
        flush() {
            return search.flush();
        },
        destroy() {
            search.cancel();
            queryLatest.abort();
            input.removeEventListener('input', handleInput);
        },
    };
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = { createAutocomplete };
}
