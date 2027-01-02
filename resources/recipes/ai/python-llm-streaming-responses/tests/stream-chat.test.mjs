import assert from "node:assert/strict";
import test from "node:test";

import { streamChat } from "../stream-chat.js";

function sseResponse(frames, { status = 200, chunkSize = null } = {}) {
  const wire = frames.map((f) => f + "\n").join("");
  const bytes = new TextEncoder().encode(wire);
  const chunks = [];
  if (chunkSize) {
    for (let i = 0; i < bytes.length; i += chunkSize) {
      chunks.push(bytes.slice(i, i + chunkSize));
    }
  } else {
    chunks.push(bytes);
  }
  const body = new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
  return new Response(body, {
    status,
    headers: { "content-type": "text/event-stream" },
  });
}

function mockFetch(response) {
  return () => Promise.resolve(response);
}

test("delivers events in order and resolves the terminal event", async () => {
  const frames = [
    "event: started\ndata: {}\n",
    "event: token\ndata: {\"text\":\"a\"}\n",
    "event: token\ndata: {\"text\":\"b\"}\n",
    "event: usage\ndata: {\"total_tokens\":9}\n",
    "event: completed\ndata: {\"status\":\"completed\"}\n",
  ];
  const original = globalThis.fetch;
  globalThis.fetch = mockFetch(sseResponse(frames, { chunkSize: 7 }));
  try {
    const seen = [];
    const terminal = await streamChat({
      url: "http://x/chat/stream",
      message: "hi",
      onEvent: (e) => seen.push(e.event),
    });
    assert.deepEqual(seen, ["started", "token", "token", "usage", "completed"]);
    assert.equal(terminal.event, "completed");
  } finally {
    globalThis.fetch = original;
  }
});

test("throws when the stream ends without a terminal event", async () => {
  const frames = ["event: token\ndata: {\"text\":\"a\"}\n"];
  const original = globalThis.fetch;
  globalThis.fetch = mockFetch(sseResponse(frames));
  try {
    await assert.rejects(
      streamChat({ url: "http://x", message: "hi", onEvent: () => {} }),
      /terminal event/,
    );
  } finally {
    globalThis.fetch = original;
  }
});

test("throws on non-2xx responses", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = mockFetch(new Response("nope", { status: 500 }));
  try {
    await assert.rejects(
      streamChat({ url: "http://x", message: "hi", onEvent: () => {} }),
      /HTTP 500/,
    );
  } finally {
    globalThis.fetch = original;
  }
});

test("treats incomplete and failed as terminal outcomes", async () => {
  const frames = [
    "event: token\ndata: {\"text\":\"partial\"}\n",
    "event: incomplete\ndata: {\"reason\":\"max_output_tokens\"}\n",
  ];
  const original = globalThis.fetch;
  globalThis.fetch = mockFetch(sseResponse(frames));
  try {
    const terminal = await streamChat({ url: "http://x", message: "hi", onEvent: () => {} });
    assert.equal(terminal.event, "incomplete");
    assert.equal(JSON.parse(terminal.data).reason, "max_output_tokens");
  } finally {
    globalThis.fetch = original;
  }
});

test("holds split multi-byte UTF-8 characters across chunks", async () => {
  // "áéíóú" inside the token text; chunk boundaries at every byte position
  // must never produce replacement characters.
  const text = "áéíóú";
  const frames = [
    `event: token\ndata: {"text":"${text}"}\n`,
    "event: completed\ndata: {}\n",
  ];
  const original = globalThis.fetch;
  globalThis.fetch = mockFetch(sseResponse(frames, { chunkSize: 1 }));
  try {
    const events = [];
    await streamChat({ url: "http://x", message: "hi", onEvent: (e) => events.push(e) });
    const token = events.find((e) => e.event === "token");
    assert.equal(JSON.parse(token.data).text, text);
    assert.ok(!JSON.stringify(events).includes("�"), "no replacement characters");
  } finally {
    globalThis.fetch = original;
  }
});
