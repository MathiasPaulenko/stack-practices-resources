export function createSSEParser(onEvent) {
  let buffer = "";
  let dataLines = [];
  let eventName = "message";
  let eventId = null;
  let retry = null;

  function resetEvent() {
    dataLines = [];
    eventName = "message";
    eventId = null;
    retry = null;
  }

  function dispatchEvent() {
    if (dataLines.length > 0) {
      onEvent({
        event: eventName,
        data: dataLines.join("\n"),
        id: eventId,
        retry,
      });
    }
    resetEvent();
  }

  function processLine(rawLine) {
    const line = rawLine.endsWith("\r") ? rawLine.slice(0, -1) : rawLine;

    if (line === "") {
      dispatchEvent();
      return;
    }
    if (line.startsWith(":")) {
      return;
    }

    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) {
      value = value.slice(1);
    }

    if (field === "data") {
      dataLines.push(value);
    } else if (field === "event") {
      eventName = value || "message";
    } else if (field === "id" && !value.includes("\0")) {
      eventId = value;
    } else if (field === "retry" && /^\d+$/.test(value)) {
      retry = Number(value);
    }
  }

  return {
    feed(chunk) {
      buffer += chunk;

      while (true) {
        const lf = buffer.indexOf("\n");
        const cr = buffer.indexOf("\r");
        let index = -1;
        let width = 1;

        if (lf !== -1 && (cr === -1 || lf < cr)) {
          index = lf;
        } else if (cr !== -1) {
          index = cr;
          width = buffer[cr + 1] === "\n" ? 2 : 1;
        }

        if (index === -1) {
          break;
        }
        if (buffer[index] === "\r" && index === buffer.length - 1) {
          break;
        }

        const line = buffer.slice(0, index);
        buffer = buffer.slice(index + width);
        processLine(line);
      }
    },

    flush() {
      if (buffer.length > 0) {
        const rest = buffer;
        buffer = "";
        processLine(rest);
      }
      dispatchEvent();
    },
  };
}
