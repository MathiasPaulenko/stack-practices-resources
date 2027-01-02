import { createSSEParser } from "./sse-parser.js";

export async function streamChat({ url, message, signal, onEvent }) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
    signal,
  });

  if (!response.ok) {
    throw new Error(`Stream request failed with HTTP ${response.status}`);
  }
  if (!response.body) {
    throw new Error("This browser does not expose a readable response body");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let terminalEvent = null;

  const parser = createSSEParser((event) => {
    if (["completed", "incomplete", "failed", "error"].includes(event.event)) {
      terminalEvent = event;
    }
    onEvent(event);
  });

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      parser.feed(decoder.decode(value, { stream: true }));
    }

    parser.feed(decoder.decode());
    parser.flush();
  } finally {
    reader.releaseLock();
  }

  if (!terminalEvent) {
    throw new Error("The stream ended before a terminal event");
  }
  return terminalEvent;
}
