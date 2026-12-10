package sse

import (
	"bufio"
	"context"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"runtime"
	"strconv"
	"strings"
	"testing"
	"time"
)

// frameReader reads one SSE frame (terminated by a blank line) with a
// deadline, the way a real client receives it over the network.
func readFrame(t *testing.T, body io.Reader, br *bufio.Reader, timeout time.Duration) string {
	t.Helper()
	type result struct {
		frame string
		err   error
	}
	ch := make(chan result, 1)
	go func() {
		var sb strings.Builder
		for {
			line, err := br.ReadString('\n')
			if err != nil {
				ch <- result{sb.String(), err}
				return
			}
			sb.WriteString(line)
			if line == "\n" {
				ch <- result{sb.String(), nil}
				return
			}
		}
	}()
	select {
	case r := <-ch:
		if r.err != nil {
			t.Fatalf("reading frame: %v (partial %q)", r.err, r.frame)
		}
		return r.frame
	case <-time.After(timeout):
		t.Fatalf("no frame arrived within %s — the stream is not incremental", timeout)
		return ""
	}
}

func connect(t *testing.T, url string) (*http.Response, *bufio.Reader, context.CancelFunc) {
	t.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		t.Fatal(err)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		cancel()
		t.Fatal(err)
	}
	return resp, bufio.NewReader(resp.Body), cancel
}

func TestEncodeMultilineData(t *testing.T) {
	ev := Event{ID: "7", Name: "note", Data: "line one\nline two\r\nline three"}
	frame, err := ev.Encode()
	if err != nil {
		t.Fatal(err)
	}
	want := "id: 7\nevent: note\ndata: line one\ndata: line two\ndata: line three\n\n"
	if string(frame) != want {
		t.Fatalf("got %q want %q", frame, want)
	}
}

func TestEncodeRejectsNewlineInID(t *testing.T) {
	ev := Event{ID: "1\nevent: injected", Data: "x"}
	if _, err := ev.Encode(); err == nil {
		t.Fatal("expected error for newline in ID")
	}
}

func TestStreamDeliversIncrementally(t *testing.T) {
	hub := NewHub(16, 3)
	replay := NewRingBuffer(16)
	handler := NewHandler(hub, HandlerOptions{Heartbeat: time.Hour, Replay: replay})
	srv := httptest.NewServer(handler)
	defer srv.Close()

	resp, br, cancel := connect(t, srv.URL)
	defer cancel()
	defer resp.Body.Close()

	// The first frame must arrive BEFORE the second broadcast is even sent.
	// A buffered implementation only delivers everything at the end.
	replay.Append(Event{Name: "tick", Data: "1"})
	hub.Broadcast(Event{ID: "1", Name: "tick", Data: "1"})

	frame := readFrame(t, resp.Body, br, 2*time.Second)
	if !strings.Contains(frame, "data: 1") {
		t.Fatalf("first frame %q does not carry the first event", frame)
	}
}

func TestHandlerSendsNoConnectionHeader(t *testing.T) {
	hub := NewHub(16, 3)
	handler := NewHandler(hub, HandlerOptions{Heartbeat: time.Hour})
	srv := httptest.NewServer(handler)
	defer srv.Close()

	resp, _, cancel := connect(t, srv.URL)
	defer cancel()
	defer resp.Body.Close()

	if got := resp.Header.Get("Connection"); got != "" {
		t.Fatalf("Connection header %q should not be set on SSE responses", got)
	}
	if ct := resp.Header.Get("Content-Type"); ct != "text/event-stream" {
		t.Fatalf("Content-Type %q", ct)
	}
}

func TestLastEventIDReplay(t *testing.T) {
	hub := NewHub(16, 3)
	replay := NewRingBuffer(16)
	handler := NewHandler(hub, HandlerOptions{Heartbeat: time.Hour, Replay: replay})
	srv := httptest.NewServer(handler)
	defer srv.Close()

	for _, data := range []string{"a", "b", "c"} {
		ev := Event{Name: "tick", Data: data}
		ev.ID = replay.Append(ev)
		hub.Broadcast(ev) // nobody is listening; only the ring retains them
	}

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	req, _ := http.NewRequestWithContext(ctx, http.MethodGet, srv.URL, nil)
	req.Header.Set("Last-Event-ID", "1")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	br := bufio.NewReader(resp.Body)

	f1 := readFrame(t, resp.Body, br, 2*time.Second)
	f2 := readFrame(t, resp.Body, br, 2*time.Second)
	got := f1 + f2
	if !strings.Contains(got, "data: b") || !strings.Contains(got, "data: c") {
		t.Fatalf("replay frames missing: %q", got)
	}
	if strings.Contains(got, "data: a") {
		t.Fatalf("event a (id 1) should not be replayed after Last-Event-ID 1: %q", got)
	}
}

func TestResetWhenIDFellOutOfBuffer(t *testing.T) {
	hub := NewHub(16, 3)
	replay := NewRingBuffer(2) // retains only 2 events
	handler := NewHandler(hub, HandlerOptions{Heartbeat: time.Hour, Replay: replay})
	srv := httptest.NewServer(handler)
	defer srv.Close()

	for i := 0; i < 5; i++ {
		ev := Event{Name: "tick", Data: strconv.Itoa(i)}
		ev.ID = replay.Append(ev)
	}

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	req, _ := http.NewRequestWithContext(ctx, http.MethodGet, srv.URL, nil)
	req.Header.Set("Last-Event-ID", "1") // ids 4,5 retained; 1 fell out
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	br := bufio.NewReader(resp.Body)

	frame := readFrame(t, resp.Body, br, 2*time.Second)
	if !strings.Contains(frame, "event: reset") {
		t.Fatalf("expected reset event first, got %q", frame)
	}
}

func TestSlowConsumerIsEvicted(t *testing.T) {
	hub := NewHub(4, 3) // buffer 4, tolerate 3 consecutive drops
	c := hub.Subscribe()
	// never drain c.C: this client is the slow consumer

	for i := 0; i < 4+3; i++ {
		hub.Broadcast(Event{ID: strconv.Itoa(i), Data: "x"})
	}

	stats := hub.Stats()
	if stats["evictions"] != 1 {
		t.Fatalf("expected 1 eviction, got %v", stats)
	}
	// The evicted client's channel must end up closed after its buffer drains.
	for {
		select {
		case _, ok := <-c.C:
			if !ok {
				return // closed: pass
			}
		default:
			t.Fatal("channel neither drained nor closed after eviction")
		}
	}
}

func TestHubShutdownClosesClients(t *testing.T) {
	hub := NewHub(4, 3)
	c := hub.Subscribe()
	hub.Shutdown()
	select {
	case _, ok := <-c.C:
		if ok {
			t.Fatal("channel should be closed after shutdown")
		}
	case <-time.After(time.Second):
		t.Fatal("channel not closed after shutdown")
	}
}

func TestDisconnectCleansUpWithoutLeaks(t *testing.T) {
	baseline := runtime.NumGoroutine()

	hub := NewHub(16, 3)
	handler := NewHandler(hub, HandlerOptions{Heartbeat: 50 * time.Millisecond})
	srv := httptest.NewServer(handler)
	defer srv.Close()

	const cycles = 20
	for i := 0; i < cycles; i++ {
		_, _, cancel := connect(t, srv.URL)
		cancel() // client walks away
	}

	// Goroutines take a moment to unwind; poll instead of sleeping a fixed time.
	deadline := time.Now().Add(3 * time.Second)
	var final int
	for time.Now().Before(deadline) {
		runtime.GC()
		final = runtime.NumGoroutine()
		if final <= baseline+1 { // the httptest server itself may hold one
			break
		}
		time.Sleep(25 * time.Millisecond)
	}
	if final > baseline+1 {
		t.Fatalf("goroutine leak: baseline %d, after %d disconnects %d", baseline, cycles, final)
	}
	stats := hub.Stats()
	if stats["clients"] != 0 {
		t.Fatalf("hub still tracks %d clients after disconnects", stats["clients"])
	}
	if stats["unsubscribes"] != cycles {
		t.Fatalf("expected %d unsubscribes, got %d", cycles, stats["unsubscribes"])
	}
	fmt.Printf("goroutines baseline=%d after=%d cycles=%d\n", baseline, final, cycles)
}
