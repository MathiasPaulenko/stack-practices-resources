const assert = require('node:assert/strict');

const { debounce } = require('../src/debounce');

const writes = [];
const saveDraft = debounce((data) => writes.push(data), 50);

saveDraft('draft');
saveDraft.flush();

saveDraft('discard');
saveDraft.cancel();

setTimeout(() => {
    assert.deepEqual(writes, ['draft']);
    console.log(JSON.stringify(writes));
}, 100);
