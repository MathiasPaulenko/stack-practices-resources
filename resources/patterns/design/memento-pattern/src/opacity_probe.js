"use strict";

const { EditorMemento } = require("./mementoPattern.js");

class FrozenPublicSnapshot {
  constructor() {
    this._state = Object.freeze({ content: "draft", cursor: 5 });
  }
}

if (require.main === module) {
  const hidden = new EditorMemento("draft", 5, 1);
  console.log("WeakMap snapshot keys:", JSON.stringify(Object.keys(hidden)));
  console.log("WeakMap snapshot _state:", String(hidden._state));
  console.log("WeakMap snapshot JSON:", JSON.stringify(hidden));

  const publicSnapshot = new FrozenPublicSnapshot();
  console.log("frozen public read:", publicSnapshot._state.content);
  try {
    publicSnapshot._state.content = "changed";
  } catch (error) {
    console.log("frozen public mutation:", error.name);
  }

  try {
    new Function("const snapshot = {}; snapshot.#state;");
    console.log("hash field outside class: compiled");
  } catch (error) {
    console.log("hash field outside class:", `${error.name}: ${error.message}`);
  }
}
