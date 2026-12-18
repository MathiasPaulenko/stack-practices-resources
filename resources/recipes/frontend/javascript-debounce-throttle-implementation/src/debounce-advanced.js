const { debounce } = require('./debounce');

function debounceAdvanced(fn, delay, options = {}) {
    return debounce(fn, delay, options);
}

module.exports = { debounceAdvanced };
