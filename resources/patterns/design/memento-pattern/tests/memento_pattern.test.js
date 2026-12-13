const test = require("node:test");
const assert = require("node:assert/strict");

const { EditorMemento, TextEditor, History } = require("../src/mementoPattern.js");

test("snapshot hides its state from caretaker code", () => {
  const memento = new EditorMemento("draft", 5, 1);

  assert.equal(memento._state, undefined);
  assert.deepEqual(Object.keys(memento), []);
});

test("restore is symmetric for content and cursor", () => {
  const editor = new TextEditor();
  editor.type("ab");
  editor.type("ef");
  editor.moveCursor(2);
  const memento = editor.save();

  editor.type("cd");
  assert.equal(editor.content, "abcdef");

  editor.restore(memento);
  assert.equal(editor.content, "abef");
  assert.equal(editor.cursor, 2);
});

test("mid-text insertion preserves the tail", () => {
  const editor = new TextEditor();
  editor.type("ab");
  editor.type("ef");
  editor.moveCursor(2);
  editor.type("cd");

  assert.equal(editor.content, "abcdef");
});

test("restore rejects an unsupported schema version", () => {
  const editor = new TextEditor();
  const stale = new EditorMemento("draft", 5, 0);

  assert.throws(() => editor.restore(stale), /Unsupported memento version 0/);
});

test("bounded history drops the oldest snapshot", () => {
  const editor = new TextEditor();
  const history = new History(2);
  const first = editor.save();
  editor.type("a");
  const second = editor.save();
  editor.type("b");
  const third = editor.save();

  history.push(first);
  history.push(second);
  history.push(third);

  assert.equal(history.size, 2);
  assert.equal(history.pop(), third);
  assert.equal(history.pop(), second);
  assert.equal(history.pop(), null);
});
