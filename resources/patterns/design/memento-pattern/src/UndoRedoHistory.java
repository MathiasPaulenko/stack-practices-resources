import java.util.ArrayDeque;
import java.util.Deque;

class UndoRedoHistory {
    private final TextEditor editor;
    private final Deque<Snapshot> undoStack = new ArrayDeque<>();
    private final Deque<Snapshot> redoStack = new ArrayDeque<>();
    private final boolean clearRedoOnCheckpoint;

    UndoRedoHistory(TextEditor editor, boolean clearRedoOnCheckpoint) {
        this.editor = editor;
        this.clearRedoOnCheckpoint = clearRedoOnCheckpoint;
    }

    public void checkpoint() {
        undoStack.push(editor.save());
        if (clearRedoOnCheckpoint) redoStack.clear();
    }

    public boolean undo() {
        if (undoStack.size() < 2) return false;
        redoStack.push(undoStack.pop());
        editor.restore(undoStack.peek());
        return true;
    }

    public boolean redo() {
        if (redoStack.isEmpty()) return false;
        Snapshot next = redoStack.pop();
        undoStack.push(next);
        editor.restore(next);
        return true;
    }
}
