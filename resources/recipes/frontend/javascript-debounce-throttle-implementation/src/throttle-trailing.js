const { throttle } = require('./throttle');

function throttleTrailing(fn, interval) {
    return throttle(fn, interval, { leading: true, trailing: true });
}

module.exports = { throttleTrailing };
