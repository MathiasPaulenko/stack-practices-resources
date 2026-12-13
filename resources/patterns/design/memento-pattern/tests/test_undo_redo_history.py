import unittest

from src.memento_pattern import TextEditor
from src.undo_redo_history import UndoRedoHistory


def branch(clear_redo_on_checkpoint: bool):
    editor = TextEditor()
    history = UndoRedoHistory(
        editor,
        clear_redo_on_checkpoint=clear_redo_on_checkpoint,
    )

    editor.type("A")
    history.checkpoint()
    editor.type("B")
    history.checkpoint()
    history.undo()

    editor.type("C")
    history.checkpoint()

    return editor, history


class UndoRedoHistoryTests(unittest.TestCase):
    def test_guarded_redo_clears_stale_future_when_checkpoint_branches(self):
        editor, history = branch(clear_redo_on_checkpoint=True)

        self.assertEqual(editor.content, "AC")
        self.assertFalse(history.redo())
        self.assertEqual(editor.content, "AC")

    def test_naive_redo_keeps_stale_future_for_comparison(self):
        editor, history = branch(clear_redo_on_checkpoint=False)

        self.assertTrue(history.redo())
        self.assertEqual(editor.content, "AB")

    def test_undo_returns_false_before_previous_checkpoint_exists(self):
        editor = TextEditor()
        history = UndoRedoHistory(editor, clear_redo_on_checkpoint=True)

        editor.type("A")
        history.checkpoint()

        self.assertFalse(history.undo())
        self.assertEqual(editor.content, "A")


if __name__ == "__main__":
    unittest.main()
