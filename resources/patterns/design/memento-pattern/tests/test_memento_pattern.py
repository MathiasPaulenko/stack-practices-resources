import unittest

from src.memento_pattern import EditorMemento, History, TextEditor


class MementoPatternTests(unittest.TestCase):
    def test_restore_is_symmetric_for_content_and_cursor(self):
        editor = TextEditor()
        editor.type("ab")
        editor.type("ef")
        editor.move_cursor(2)
        memento = editor.save()

        editor.type("cd")
        self.assertEqual(editor.content, "abcdef")

        editor.restore(memento)
        self.assertEqual(editor.content, "abef")
        self.assertEqual(editor.cursor, 2)

    def test_mid_text_insertion_preserves_tail(self):
        editor = TextEditor()
        editor.type("ab")
        editor.type("ef")
        editor.move_cursor(2)
        editor.type("cd")

        self.assertEqual(editor.content, "abcdef")

    def test_restore_rejects_unsupported_schema_version(self):
        editor = TextEditor()
        stale = EditorMemento("draft", 5, version=0)

        with self.assertRaisesRegex(ValueError, "Unsupported memento version 0"):
            editor.restore(stale)

    def test_bounded_history_drops_oldest_snapshot(self):
        editor = TextEditor()
        history = History(limit=2)
        first = editor.save()
        editor.type("a")
        second = editor.save()
        editor.type("b")
        third = editor.save()

        history.push(first)
        history.push(second)
        history.push(third)

        self.assertEqual(len(history), 2)
        self.assertIs(history.pop(), third)
        self.assertIs(history.pop(), second)
        self.assertIsNone(history.pop())


if __name__ == "__main__":
    unittest.main()
