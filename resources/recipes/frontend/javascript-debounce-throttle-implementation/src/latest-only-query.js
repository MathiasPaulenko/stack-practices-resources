function createLatestOnlyQuery(execute) {
    if (typeof execute !== 'function') {
        throw new TypeError('createLatestOnlyQuery expects a function');
    }

    let requestId = 0;
    let activeController;

    async function queryLatest(input) {
        requestId += 1;
        const currentId = requestId;

        if (activeController) {
            activeController.abort();
        }
        activeController = new AbortController();

        try {
            const result = await execute(input, activeController.signal);
            if (currentId !== requestId) {
                return { state: 'stale' };
            }
            return { state: 'current', result };
        } catch (error) {
            if (error && error.name === 'AbortError') {
                return { state: 'cancelled' };
            }
            if (currentId !== requestId) {
                return { state: 'stale' };
            }
            throw error;
        }
    }

    queryLatest.abort = () => {
        requestId += 1;
        if (activeController) {
            activeController.abort();
        }
        activeController = undefined;
    };

    return queryLatest;
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = { createLatestOnlyQuery };
}
