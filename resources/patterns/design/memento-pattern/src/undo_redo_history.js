"use strict";

class UndoRedoHistory {
  constructor(editor, { clearRedoOnCheckpoint }) {
    this.editor = editor;
    this.undoStack = [];
    this.redoStack = [];
    this.clearRedoOnCheckpoint = clearRedoOnCheckpoint;
  }

  checkpoint() {
    this.undoStack.push(this.editor.save());
    if (this.clearRedoOnCheckpoint) this.redoStack.length = 0;
  }

  undo() {
    if (this.undoStack.length < 2) return false;
    this.redoStack.push(this.undoStack.pop());
    this.editor.restore(this.undoStack[this.undoStack.length - 1]);
    return true;
  }

  redo() {
    if (this.redoStack.length === 0) return false;
    const next = this.redoStack.pop();
    this.undoStack.push(next);
    this.editor.restore(next);
    return true;
  }
}

module.exports = { UndoRedoHistory };
