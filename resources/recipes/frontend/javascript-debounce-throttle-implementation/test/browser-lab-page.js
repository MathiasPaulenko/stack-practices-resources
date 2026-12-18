window.runEventLab = function runEventLab(config) {
    const input = document.querySelector('#lab-input');
    const scroller = document.querySelector('#lab-scroller');
    const resizeTarget = document.querySelector('#lab-resize-target');
    const streamLength = config.events;
    const callbacks = [];

    function busyWork(milliseconds) {
        const start = performance.now();
        while (performance.now() - start < milliseconds) {
            // Intentional synchronous work: the lab measures callback cost, not network latency.
        }
        return performance.now() - start;
    }

    function latestValue() {
        if (config.scenario === 'input') return input.value;
        if (config.scenario === 'scroll') return window.__labScrollIndex;
        return window.__labResizeIndex;
    }

    function record(event) {
        if (config.scenario === 'resize' && config.strategy !== 'resizeobserver' && (!event || event.labSynthetic !== true)) {
            return;
        }
        const workMs = busyWork(config.workMs);
        const ended = performance.now();
        callbacks.push({
            at: ended - window.__labStreamStart,
            workMs,
            value: latestValue(),
        });
    }

    function rafThrottle(fn) {
        let queued = false;
        let latestArgs;
        let latestThis;
        return function runRaf(...args) {
            latestArgs = args;
            latestThis = this;
            if (queued) return;
            queued = true;
            requestAnimationFrame(() => {
                queued = false;
                fn.apply(latestThis, latestArgs);
            });
        };
    }

    const handlers = {
        raw: record,
        debounce: window.labDebounce(record, config.waitMs),
        throttle: window.labThrottle(record, config.waitMs),
        raf: rafThrottle(record),
    };
    const handler = handlers[config.strategy];
    const target = config.scenario === 'input' ? input : config.scenario === 'scroll' ? scroller : window;
    const eventName = config.scenario === 'input' ? 'input' : config.scenario === 'scroll' ? 'scroll' : 'resize';

    let resizeObserver;
    if (config.strategy === 'resizeobserver') {
        let lastWidth = resizeTarget.offsetWidth;
        resizeObserver = new ResizeObserver(() => {
            const width = resizeTarget.offsetWidth;
            if (width === lastWidth) return;
            lastWidth = width;
            record();
        });
        resizeObserver.observe(resizeTarget);
    } else {
        target.addEventListener(eventName, handler);
    }

    return new Promise((resolve) => {
        let sent = 0;
        let lastEventAt = null;
        window.__labStreamStart = performance.now();

        function finish() {
            window.setTimeout(() => {
                if (resizeObserver) {
                    resizeObserver.disconnect();
                }
                const totalWorkMs = callbacks.reduce((sum, item) => sum + item.workMs, 0);
                resolve({
                    scenario: config.scenario,
                    strategy: config.strategy,
                    eventsSent: sent,
                    callbackCount: callbacks.length,
                    totalWorkMs,
                    streamDurationMs: lastEventAt,
                    finishedAt: performance.now() - window.__labStreamStart,
                    firstCallbackAt: callbacks.length ? callbacks[0].at : null,
                    lastCallbackAt: callbacks.length ? callbacks.at(-1).at : null,
                    lastValue: callbacks.length ? callbacks.at(-1).value : null,
                    callbacks,
                });
            }, config.waitMs + 220);
        }

        function emitOne() {
            if (config.scenario === 'input') {
                input.value = `q${sent}`;
                input.dispatchEvent(new Event('input', { bubbles: true }));
            } else if (config.scenario === 'scroll') {
                window.__labScrollIndex = sent;
                scroller.dispatchEvent(new Event('scroll'));
            } else {
                window.__labResizeIndex = sent;
                resizeTarget.style.width = `${100 + sent}px`;
                const resizeEvent = new Event('resize');
                resizeEvent.labSynthetic = true;
                window.dispatchEvent(resizeEvent);
            }
            sent += 1;
            lastEventAt = performance.now() - window.__labStreamStart;
        }

        function emitDueEvents(frameTime) {
            const elapsed = frameTime - window.__labStreamStart;
            while (sent < streamLength && sent * config.intervalMs <= elapsed) {
                emitOne();
            }

            if (sent < streamLength) {
                requestAnimationFrame(emitDueEvents);
            } else {
                finish();
            }
        }

        requestAnimationFrame(emitDueEvents);
    });
};
