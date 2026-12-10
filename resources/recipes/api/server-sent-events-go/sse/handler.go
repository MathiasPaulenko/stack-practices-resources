package sse

import (
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"strconv"
	"time"
)

// HandlerOptions tunes the SSE handler.
type HandlerOptions struct {
	Heartbeat      time.Duration // interval for keep-alive comments; default 25s
	WriteTimeout   time.Duration // per-write deadline; default 10s
	SendXAccel     bool          // send X-Accel-Buffering: no (disable nginx buffering app-side)
	Replay         *RingBuffer   // replay store; nil disables Last-Event-ID support
	OnFlushError   func(error)   // observability hook; nil logs nothing
	RetryMillis    int           // suggested client reconnection delay; 0 omits the field
}

// NewHandler returns the production SSE handler. The handler:
//   - replays missed events when the client sends Last-Event-ID, deduplicating
//     against live delivery by monotonic ID,
//   - sends a reset event when the client's position fell out of the buffer,
//   - checks every write/flush error and tears down instead of leaking,
//   - exits on hub eviction or shutdown (channel close) and on client
//     disconnect (request context).
func NewHandler(hub *Hub, opts HandlerOptions) http.Handler {
	if opts.Heartbeat <= 0 {
		opts.Heartbeat = 25 * time.Second
	}
	if opts.WriteTimeout <= 0 {
		opts.WriteTimeout = 10 * time.Second
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		rc := http.NewResponseController(w)

		h := w.Header()
		h.Set("Content-Type", "text/event-stream")
		h.Set("Cache-Control", "no-cache")
		if opts.SendXAccel {
			// nginx honors this even with proxy_buffering on; harmless elsewhere.
			h.Set("X-Accel-Buffering", "no")
		}
		// Deliberately no "Connection: keep-alive": it is hop-by-hop, invalid
		// in HTTP/2, and HTTP/1.1 keeps connections open by default anyway.
		h.Del("Connection")

		w.WriteHeader(http.StatusOK)

		// Flush headers immediately: the client must know the stream is
		// established even if the first event is minutes away.
		if err := rc.SetWriteDeadline(time.Now().Add(10 * time.Second)); err == nil {
			if err := rc.Flush(); err != nil {
				if opts.OnFlushError != nil {
					opts.OnFlushError(err)
				}
				return
			}
		}

		client := hub.Subscribe()
		defer hub.Unsubscribe(client)

		write := func(p []byte) error {
			if err := rc.SetWriteDeadline(time.Now().Add(opts.WriteTimeout)); err != nil {
				return err
			}
			if _, err := w.Write(p); err != nil {
				return err
			}
			if err := rc.Flush(); err != nil {
				if opts.OnFlushError != nil {
					opts.OnFlushError(err)
				}
				return err
			}
			return nil
		}

		// Replay before entering the live loop. We subscribe first so no event
		// is lost in the gap, then dedupe by ID: anything already replayed is
		// skipped when it arrives again on the live channel.
		var written int64
		if opts.Replay != nil {
			if lastID := r.Header.Get("Last-Event-ID"); lastID != "" {
				missed, fellOut := opts.Replay.Since(lastID)
				if fellOut {
					rst, _ := Event{Name: "reset", Data: `{"reason":"id out of replay window"}`}.Encode()
					if err := write(rst); err != nil {
						return
					}
				}
				for _, ev := range missed {
					frame, err := ev.Encode()
					if err != nil {
						continue
					}
					if err := write(frame); err != nil {
						return
					}
					if id, err := strconv.ParseInt(ev.ID, 10, 64); err == nil && id > written {
						written = id
					}
				}
			}
		}

		if opts.RetryMillis > 0 {
			hello, _ := Event{Name: "connected", Data: `{"status":"ok"}`, Retry: opts.RetryMillis}.Encode()
			if err := write(hello); err != nil {
				return
			}
		}

		heartbeat := time.NewTicker(opts.Heartbeat)
		defer heartbeat.Stop()
		done := r.Context().Done()

		for {
			select {
			case <-done:
				return
			case ev, ok := <-client.C:
				if !ok {
					// Evicted for falling behind or hub shutdown. Closing the
					// response is deliberate: the client reconnects and replays.
					return
				}
				if id, err := strconv.ParseInt(ev.ID, 10, 64); err == nil && id <= written {
					continue // already delivered during replay
				}
				frame, err := ev.Encode()
				if err != nil {
					slog.Warn("sse: dropping unencodable event", "error", err)
					continue
				}
				if err := write(frame); err != nil {
					return
				}
			case <-heartbeat.C:
				if err := write(Comment("heartbeat")); err != nil {
					return
				}
			}
		}
	})
}

// NaiveHandler is the broken-by-design handler used for comparison in the
// lab: it flushes, so events do reach the client, but it never watches the
// request context and ignores write errors. The client sees a normal stream
// until they disconnect; then the goroutine spins forever. Do not copy it.
func NaiveHandler() http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		flusher, _ := w.(http.Flusher)
		tick := time.NewTicker(time.Second)
		for t := range tick.C {
			// errors ignored on purpose: the connection may be long gone and
			// this goroutine keeps spinning — that is the leak.
			fmt.Fprintf(w, "data: %d\n\n", t.Unix())
			if flusher != nil {
				flusher.Flush()
			}
		}
	})
}

var ErrStreamingUnsupported = errors.New("streaming unsupported")
