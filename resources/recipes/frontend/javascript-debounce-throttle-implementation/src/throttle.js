function throttle(fn, wait, { leading = true, trailing = true } = {}) {
    if (typeof fn !== 'function') {
        throw new TypeError('throttle expects a function');
    }
    if (!leading && !trailing) {
        throw new TypeError('throttle needs at least one active edge');
    }
    if (!Number.isFinite(wait) || wait < 0) {
        throw new TypeError('throttle wait must be a non-negative number');
    }

    let timer;
    let lastArgs;
    let lastThis;
    let result;
    let lastInvokeTime;
    let suppressed = false;

    function invoke(now) {
        lastInvokeTime = now;
        const args = lastArgs;
        const context = lastThis;
        lastArgs = undefined;
        lastThis = undefined;
        suppressed = false;
        result = fn.apply(context, args);
        return result;
    }

    function schedule(delay) {
        timer = setTimeout(() => {
            timer = undefined;
            if (trailing && suppressed) {
                invoke(Date.now());
            } else {
                lastArgs = undefined;
                lastThis = undefined;
                suppressed = false;
            }
        }, delay);
    }

    function throttled(...args) {
        const now = Date.now();
        lastArgs = args;
        lastThis = this;

        if (lastInvokeTime === undefined) {
            if (leading) {
                return invoke(now);
            }
            suppressed = true;
            if (trailing && timer === undefined) {
                schedule(wait);
            }
            return result;
        }

        const remaining = wait - (now - lastInvokeTime);

        if (remaining <= 0) {
            if (timer !== undefined) {
                clearTimeout(timer);
                timer = undefined;
            }
            if (leading) {
                return invoke(now);
            }
            suppressed = true;
            if (trailing) {
                schedule(wait);
            }
            return result;
        }

        suppressed = true;
        if (trailing && timer === undefined) {
            schedule(remaining);
        }
        return result;
    }

    throttled.cancel = () => {
        if (timer !== undefined) {
            clearTimeout(timer);
        }
        timer = undefined;
        lastArgs = undefined;
        lastThis = undefined;
        lastInvokeTime = undefined;
        suppressed = false;
    };

    throttled.flush = () => {
        if (timer === undefined || !trailing || !suppressed) {
            return undefined;
        }
        clearTimeout(timer);
        timer = undefined;
        return invoke(Date.now());
    };

    throttled.pending = () => timer !== undefined;

    return throttled;
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = { throttle };
}
