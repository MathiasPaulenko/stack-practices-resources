"""Undo/redo caretaker that invalidates stale redo branches."""

from __future__ import annotations

from src.memento_pattern import EditorMemento, TextEditor


class UndoRedoHistory:
    """Caretaker: stores snapshots without inspecting their contents."""

    def __init__(self, editor: TextEditor, *, clear_redo_on_checkpoint: bool):
        self._editor = editor
        self._undo_stack: list[EditorMemento] = []
        self._redo_stack: list[EditorMemento] = []
        self._clear_redo_on_checkpoint = clear_redo_on_checkpoint

    def checkpoint(self) -> None:
        self._undo_stack.append(self._editor.save())
        if self._clear_redo_on_checkpoint:
            self._redo_stack.clear()

    def undo(self) -> bool:
        if len(self._undo_stack) < 2:
            return False
        self._redo_stack.append(self._undo_stack.pop())
        self._editor.restore(self._undo_stack[-1])
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        next_snapshot = self._redo_stack.pop()
        self._undo_stack.append(next_snapshot)
        self._editor.restore(next_snapshot)
        return True
