const test = require("node:test");
const assert = require("node:assert/strict");

const { TextEditor } = require("../src/mementoPattern.js");
const { UndoRedoHistory } = require("../src/undo_redo_history.js");

function branch(clearRedoOnCheckpoint) {
  const editor = new TextEditor();
  const history = new UndoRedoHistory(editor, { clearRedoOnCheckpoint });

  editor.type("A");
  history.checkpoint();
  editor.type("B");
  history.checkpoint();
  history.undo();

  editor.type("C");
  history.checkpoint();

  return { editor, history };
}

test("guarded redo clears the stale future when a checkpoint branches", () => {
  const { editor, history } = branch(true);

  assert.equal(editor.content, "AC");
  assert.equal(history.redo(), false);
  assert.equal(editor.content, "AC");
});

test("naive redo keeps the stale future for comparison", () => {
  const { editor, history } = branch(false);

  assert.equal(history.redo(), true);
  assert.equal(editor.content, "AB");
});

test("undo returns false before a previous checkpoint exists", () => {
  const editor = new TextEditor();
  const history = new UndoRedoHistory(editor, { clearRedoOnCheckpoint: true });

  editor.type("A");
  history.checkpoint();

  assert.equal(history.undo(), false);
  assert.equal(editor.content, "A");
});
