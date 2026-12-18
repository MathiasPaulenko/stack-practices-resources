const { debounce } = require('./debounce');

function debounceCancelable(fn, delay) {
    return debounce(fn, delay);
}

module.exports = { debounceCancelable };
