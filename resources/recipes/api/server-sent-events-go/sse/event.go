// Package sse implements a production-grade Server-Sent Events toolkit:
// spec-correct event encoding, a hub with slow-consumer policy, replay
// from a ring buffer, and a streaming HTTP handler.
package sse

import (
	"fmt"
	"strconv"
	"strings"
)

// Event is one Server-Sent Events frame. Data may contain newlines; they are
// encoded as multiple data: lines per the HTML spec.
type Event struct {
	ID    string // must not contain CR or LF
	Name  string // the event: field; empty means a plain "message" event
	Data  string // may contain newlines; each line becomes its own data: field
	Retry int    // reconnection delay in milliseconds; zero means "don't send"
}

// Encode renders the event in the text/event-stream wire format.
//
// Rules enforced here because getting them wrong corrupts the stream:
//   - Data is split on newlines, one data: line per line of payload.
//   - CR and CRLF are normalized to LF before splitting.
//   - ID and Name reject CR/LF, which would otherwise let a caller inject
//     arbitrary frames into the stream.
func (e Event) Encode() ([]byte, error) {
	if strings.ContainsAny(e.ID, "\r\n") {
		return nil, fmt.Errorf("sse: event ID %q contains a newline", e.ID)
	}
	if strings.ContainsAny(e.Name, "\r\n") {
		return nil, fmt.Errorf("sse: event name %q contains a newline", e.Name)
	}

	var b strings.Builder
	if e.ID != "" {
		b.WriteString("id: ")
		b.WriteString(e.ID)
		b.WriteByte('\n')
	}
	if e.Name != "" {
		b.WriteString("event: ")
		b.WriteString(e.Name)
		b.WriteByte('\n')
	}
	if e.Retry > 0 {
		b.WriteString("retry: ")
		b.WriteString(strconv.Itoa(e.Retry))
		b.WriteByte('\n')
	}

	data := strings.ReplaceAll(e.Data, "\r\n", "\n")
	data = strings.ReplaceAll(data, "\r", "\n")
	for _, line := range strings.Split(data, "\n") {
		b.WriteString("data: ")
		b.WriteString(line)
		b.WriteByte('\n')
	}
	b.WriteByte('\n') // blank line terminates the frame
	return []byte(b.String()), nil
}

// Comment returns a heartbeat/keep-alive frame. Comments start with ':' and
// are ignored by EventSource but count as traffic for proxies and timeouts.
func Comment(text string) []byte {
	return []byte(": " + text + "\n\n")
}
