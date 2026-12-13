import {
  EditorHistory,
  FormEditor,
  FormHistory,
  TextEditor,
} from './memento_state_typescript.mts';

const editor = new TextEditor();
const history = new EditorHistory();

history.backup(editor);
editor.type('Hello');
history.backup(editor);
editor.type(' World');
history.backup(editor);

console.log(editor.getContent());
history.undo(editor);
console.log(editor.getContent());
history.redo(editor);
console.log(editor.getContent());

const form = new FormEditor();
const formHistory = new FormHistory();
form.setField('email', 'user@test.com');
form.setStep(1);
formHistory.push(form.save());
form.setField('name', 'Alice');
form.setStep(2);

const prev = formHistory.pop();
if (prev) form.restore(prev);
console.log(form.getState().step);
