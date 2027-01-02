import assert from "node:assert/strict";
import test from "node:test";

import { createSSEParser } from "../sse-parser.js";

function collect() {
  const events = [];
  const parser = createSSEParser((event) => events.push(event));
  return { events, parser };
}

test("parses a complete event in a single chunk", () => {
  const { events, parser } = collect();
  parser.feed("event: token\ndata: {\"text\":\"hi\"}\nid: 7\n\n");
  parser.flush();
  assert.equal(events.length, 1);
  assert.deepEqual(events[0], { event: "token", data: '{"text":"hi"}', id: "7", retry: null });
});

test("handles frames split across arbitrary chunk boundaries", () => {
  const { events, parser } = collect();
  const wire = 'event: token\ndata: {"text":"hello"}\n\nevent: token\ndata: {"text":"bye"}\n\n';
  for (const char of wire) {
    parser.feed(char);
  }
  parser.flush();
  assert.equal(events.length, 2);
  assert.equal(JSON.parse(events[0].data).text, "hello");
  assert.equal(JSON.parse(events[1].data).text, "bye");
});

test("joins multi-line data fields with a newline", () => {
  const { events, parser } = collect();
  parser.feed("data: line one\ndata: line two\n\n");
  parser.flush();
  assert.equal(events[0].data, "line one\nline two");
});

test("ignores comment lines such as ping heartbeats", () => {
  const { events, parser } = collect();
  parser.feed(": ping\n\nevent: token\ndata: x\n\n");
  parser.flush();
  assert.equal(events.length, 1);
  assert.equal(events[0].event, "token");
});

test("parses CRLF line endings", () => {
  const { events, parser } = collect();
  parser.feed("event: token\r\ndata: a\r\n\r\n");
  parser.flush();
  assert.equal(events.length, 1);
  assert.equal(events[0].data, "a");
});

test("handles a CR split at the end of a chunk", () => {
  const { events, parser } = collect();
  parser.feed("event: token\r");
  parser.feed("\ndata: b\r\n\r\n");
  parser.flush();
  assert.equal(events.length, 1);
  assert.equal(events[0].data, "b");
});

test("captures retry fields as numbers", () => {
  const { events, parser } = collect();
  parser.feed("retry: 3000\ndata: x\n\n");
  parser.flush();
  assert.equal(events[0].retry, 3000);
});

test("defaults the event name to message", () => {
  const { events, parser } = collect();
  parser.feed("data: unnamed\n\n");
  parser.flush();
  assert.equal(events[0].event, "message");
});

test("does not dispatch events that have no data", () => {
  const { events, parser } = collect();
  parser.feed("event: token\n\ndata: real\n\n");
  parser.flush();
  assert.equal(events.length, 1);
  assert.equal(events[0].data, "real");
});

test("flush dispatches a trailing event without a blank line", () => {
  const { events, parser } = collect();
  parser.feed("data: tail");
  parser.flush();
  assert.equal(events.length, 1);
  assert.equal(events[0].data, "tail");
});
