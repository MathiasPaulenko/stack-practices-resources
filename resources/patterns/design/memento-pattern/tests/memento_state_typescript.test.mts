// Tests for the TypeScript state-snapshot extras. Run:
// node --experimental-strip-types --test tests/memento_state_typescript.test.ts

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

import {
  EditorHistory,
  FormEditor,
  FormHistory,
  FormMemento,
  GameCheckpoint,
  GameState,
  TextEditor,
} from '../extras/memento_state_typescript.mts';

test('undo restores the previous editor snapshot', () => {
  const editor = new TextEditor();
  const history = new EditorHistory();
  history.backup(editor);
  editor.type('Hello');
  history.backup(editor);
  history.undo(editor);
  assert.equal(editor.getContent(), '');
});

test('redo replays forward after undo', () => {
  const editor = new TextEditor();
  const history = new EditorHistory();
  history.backup(editor);
  editor.type('Hello');
  history.backup(editor);
  history.undo(editor);
  history.redo(editor);
  assert.equal(editor.getContent(), 'Hello');
});

test('new backup after undo drops the redo branch', () => {
  const editor = new TextEditor();
  const history = new EditorHistory();
  history.backup(editor);
  editor.type('A');
  history.backup(editor);
  history.undo(editor);
  editor.type('B');
  history.backup(editor);
  history.redo(editor);
  assert.equal(editor.getContent(), 'B');
});

test('undo at the oldest snapshot is a no-op', () => {
  const editor = new TextEditor();
  const history = new EditorHistory();
  history.backup(editor);
  history.undo(editor);
  history.undo(editor);
  assert.equal(editor.getContent(), '');
});

test('checkpoint is not mutated by later game state changes', () => {
  const game = new GameState();
  game.addItem('sword');
  const checkpoint = game.createCheckpoint();
  game.addItem('shield');
  game.damage(50);
  game.loadCheckpoint(checkpoint);
  assert.equal(game.getHealth(), 100);
  assert.deepEqual(game.getInventory(), ['sword']);
});

test('checkpoint inventory is copied on the way out', () => {
  const game = new GameState();
  game.addItem('sword');
  const checkpoint = game.createCheckpoint();
  if (!(checkpoint instanceof GameCheckpoint)) throw new Error('expected a game checkpoint');
  const snapshotInventory = checkpoint.getInventory();
  snapshotInventory.push('hacked-item');
  game.loadCheckpoint(checkpoint);
  assert.deepEqual(game.getInventory(), ['sword']);
});

test('form wizard restores the previous step', () => {
  const form = new FormEditor();
  const history = new FormHistory();
  form.setField('email', 'user@test.com');
  form.setStep(1);
  history.push(form.save());
  form.setField('name', 'Alice');
  form.setStep(2);
  history.push(form.save());
  form.setStep(3);

  const prev = history.pop();
  assert.ok(prev);
  form.restore(prev);
  assert.equal(form.getState().step, 2);
  assert.equal(form.getState().fields.name, 'Alice');
});

test('form snapshot does not share the fields map', () => {
  const form = new FormEditor();
  const history = new FormHistory();
  form.setField('email', 'a@b.c');
  history.push(form.save());
  form.setField('email', 'changed@b.c');
  const prev = history.pop();
  assert.ok(prev);
  form.restore(prev);
  assert.equal(form.getState().fields.email, 'a@b.c');
});

test('form history stays bounded at fifty snapshots', () => {
  const history = new FormHistory();
  for (let index = 0; index < 55; index++) {
    history.push(
      new FormMemento({ fields: { index: String(index) }, errors: {}, step: index }),
    );
  }

  let count = 0;
  while (history.pop()) count++;
  assert.equal(count, 50);
});


test('demo redo returns to the final checkpoint', () => {
  const companionRoot = fileURLToPath(new URL('..', import.meta.url));
  const result = spawnSync(
    process.execPath,
    ['--experimental-strip-types', 'extras/memento_state_typescript_demo.mts'],
    { cwd: companionRoot, encoding: 'utf-8' },
  );

  assert.equal(result.status, 0);
  assert.deepEqual(result.stdout.trim().split(/\r?\n/), [
    'Hello World',
    'Hello',
    'Hello World',
    '1',
  ]);
});
