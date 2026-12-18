// Practical: autosave with debounce
const { debounceCancelable } = require('./debounce-cancelable');

class AutoSave {
    constructor(saveFn, delay = 2000) {
        this.saveFn = saveFn;
        this.save = debounceCancelable(saveFn, delay);
    }

    onChange(data) {
        this.save(data);
    }

    forceSave(data) {
        this.save.cancel();
        this.saveFn(data);
    }

    flush() {
        return this.save.flush();
    }

    cancel() {
        this.save.cancel();
    }
}

module.exports = { AutoSave };
