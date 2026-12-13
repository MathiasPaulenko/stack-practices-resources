"use strict";

const { EditorMemento, TextEditor } = require("./mementoPattern.js");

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

function shallowCopyLab() {
  const original = { draft: "abc", tags: ["x"] };
  const shallow = { ...original };
  const deep = structuredClone(original);

  original.tags.push("corrupted");

  console.log("shallow snapshot tags:", JSON.stringify(shallow.tags));
  console.log("deep snapshot tags:", JSON.stringify(deep.tags));
}

function redoBranchLab() {
  function run(clearRedoOnCheckpoint) {
    const editor = new TextEditor();
    const history = new UndoRedoHistory(editor, { clearRedoOnCheckpoint });

    editor.type("A");
    history.checkpoint();
    editor.type("B");
    history.checkpoint();
    history.undo();

    editor.type("C");
    history.checkpoint();
    history.redo();

    return editor.content;
  }

  console.log("naive redo after new branch:", run(false));
  console.log("guarded redo after new branch:", run(true));
}

function schemaLab() {
  const editor = new TextEditor();
  const stale = new EditorMemento("legacy", 6, 0);

  try {
    editor.restore(stale);
    console.log("schema v0 restore: accepted");
  } catch (error) {
    console.log("schema v0 restore:", error.message);
  }
}

function serializationLab() {
  const state = {
    content: "draft",
    flushPendingWrites: () => true,
  };
  const serialized = JSON.parse(JSON.stringify(state));

  console.log("serialized keys:", Object.keys(serialized).join(","));
  console.log("flush survived serialization:", typeof serialized.flushPendingWrites);
}

if (require.main === module) {
  shallowCopyLab();
  redoBranchLab();
  schemaLab();
  serializationLab();
}
