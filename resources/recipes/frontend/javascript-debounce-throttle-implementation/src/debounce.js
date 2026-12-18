function debounce(fn, wait, { leading = false, trailing = true } = {}) {
    if (typeof fn !== 'function') {
        throw new TypeError('debounce expects a function');
    }
    if (!leading && !trailing) {
        throw new TypeError('debounce needs at least one active edge');
    }
    if (!Number.isFinite(wait) || wait < 0) {
        throw new TypeError('debounce wait must be a non-negative number');
    }

    let timer;
    let lastArgs;
    let lastThis;
    let result;
    let hasTrailingCall = false;

    function invoke() {
        const args = lastArgs;
        const context = lastThis;
        lastArgs = undefined;
        lastThis = undefined;
        hasTrailingCall = false;
        result = fn.apply(context, args);
        return result;
    }

    function debounced(...args) {
        const startsBurst = timer === undefined;
        lastArgs = args;
        lastThis = this;

        if (timer !== undefined) {
            clearTimeout(timer);
        }

        if (leading && startsBurst) {
            result = fn.apply(lastThis, lastArgs);
            hasTrailingCall = false;
        } else {
            hasTrailingCall = true;
        }

        timer = setTimeout(() => {
            timer = undefined;
            if (trailing && hasTrailingCall) {
                invoke();
            } else {
                lastArgs = undefined;
                lastThis = undefined;
                hasTrailingCall = false;
            }
        }, wait);

        return result;
    }

    debounced.cancel = () => {
        if (timer !== undefined) {
            clearTimeout(timer);
        }
        timer = undefined;
        lastArgs = undefined;
        lastThis = undefined;
        hasTrailingCall = false;
    };

    debounced.flush = () => {
        if (timer === undefined || !trailing || !hasTrailingCall) {
            return undefined;
        }
        clearTimeout(timer);
        timer = undefined;
        return invoke();
    };

    debounced.pending = () => timer !== undefined;

    return debounced;
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = { debounce };
}
