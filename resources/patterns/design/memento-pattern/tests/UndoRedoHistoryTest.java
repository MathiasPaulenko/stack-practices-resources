public class UndoRedoHistoryTest {
    private static class Branch {
        final TextEditor editor;
        final UndoRedoHistory history;

        Branch(TextEditor editor, UndoRedoHistory history) {
            this.editor = editor;
            this.history = history;
        }
    }

    private static Branch branch(boolean clearRedoOnCheckpoint) {
        TextEditor editor = new TextEditor();
        UndoRedoHistory history = new UndoRedoHistory(editor, clearRedoOnCheckpoint);

        editor.type("A");
        history.checkpoint();
        editor.type("B");
        history.checkpoint();
        history.undo();

        editor.type("C");
        history.checkpoint();

        return new Branch(editor, history);
    }

    private static void assertEquals(Object expected, Object actual, String message) {
        if (!expected.equals(actual)) {
            throw new AssertionError(message + " — expected " + expected + " but got " + actual);
        }
    }

    private static void assertTrue(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static void assertFalse(boolean value, String message) {
        if (value) throw new AssertionError(message);
    }

    private static void guardedRedoClearsStaleFutureWhenCheckpointBranches() {
        Branch branch = branch(true);

        assertEquals("AC", branch.editor.getContent(), "guarded branch content");
        assertFalse(branch.history.redo(), "guarded redo must be empty");
        assertEquals("AC", branch.editor.getContent(), "guarded content after redo");
    }

    private static void naiveRedoKeepsStaleFutureForComparison() {
        Branch branch = branch(false);

        assertTrue(branch.history.redo(), "naive redo must restore the stale future");
        assertEquals("AB", branch.editor.getContent(), "naive branch content");
    }

    private static void undoReturnsFalseBeforePreviousCheckpointExists() {
        TextEditor editor = new TextEditor();
        UndoRedoHistory history = new UndoRedoHistory(editor, true);

        editor.type("A");
        history.checkpoint();

        assertFalse(history.undo(), "undo without a previous checkpoint");
        assertEquals("A", editor.getContent(), "content after failed undo");
    }

    public static void main(String[] args) {
        guardedRedoClearsStaleFutureWhenCheckpointBranches();
        naiveRedoKeepsStaleFutureForComparison();
        undoReturnsFalseBeforePreviousCheckpointExists();
        System.out.println("UndoRedoHistoryTest: 3/3 passed");
    }
}
