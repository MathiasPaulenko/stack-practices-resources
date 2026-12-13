"use strict";

const { EditorMemento, TextEditor } = require("./mementoPattern.js");
const { UndoRedoHistory } = require("./undo_redo_history.js");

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
