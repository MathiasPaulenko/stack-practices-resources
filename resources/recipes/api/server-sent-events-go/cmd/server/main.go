// Lab server for the SSE in Go recipe. One binary serves the correct handler
// and the deliberately broken variants, so every row of the failure matrix
// is measured against the same codebase.
package main

import (
	_ "embed"
	"compress/gzip"
	"encoding/json"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"runtime"
	"strconv"
	"syscall"
	"time"

	"example.com/server-sent-events-go/sse"

	_ "net/http/pprof" // goroutine/heap dumps for the leak evidence captures
)

func envInt(key string, def int) int {
	if v := os.Getenv(key); v != "" {
		if n, err := strconv.Atoi(v); err == nil {
			return n
		}
	}
	return def
}

// --- gzip middleware variants --------------------------------------------

// naiveGzipWriter is the classic broken streaming middleware: it compresses
// but implements neither http.Flusher nor Unwrap, so ResponseController
// flush/deadline control dies at the wrapper.
type naiveGzipWriter struct {
	http.ResponseWriter
	gz *gzip.Writer
}

func (w *naiveGzipWriter) WriteHeader(code int) {
	w.Header().Set("Content-Encoding", "gzip")
	w.ResponseWriter.WriteHeader(code)
}

func (w *naiveGzipWriter) Write(p []byte) (int, error) {
	return w.gz.Write(p)
}

func naiveGzip(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gz := gzip.NewWriter(w)
		defer gz.Close()
		next.ServeHTTP(&naiveGzipWriter{ResponseWriter: w, gz: gz}, r)
	})
}

// flushGzipWriter does it right: Flush pushes the gzip buffer out and
// delegates to the underlying writer; Unwrap keeps ResponseController
// deadline control working.
type flushGzipWriter struct {
	http.ResponseWriter
	gz *gzip.Writer
}

func (w *flushGzipWriter) WriteHeader(code int) {
	w.Header().Set("Content-Encoding", "gzip")
	w.ResponseWriter.WriteHeader(code)
}

func (w *flushGzipWriter) Write(p []byte) (int, error) {
	return w.gz.Write(p)
}

func (w *flushGzipWriter) Flush() {
	w.gz.Flush()
	if f, ok := w.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
}

func (w *flushGzipWriter) Unwrap() http.ResponseWriter { return w.ResponseWriter }

func flushAwareGzip(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gz := gzip.NewWriter(w)
		defer gz.Close()
		next.ServeHTTP(&flushGzipWriter{ResponseWriter: w, gz: gz}, r)
	})
}

// --- server ---------------------------------------------------------------

//go:embed connlimit.html
var connlimitPage []byte

func main() {
	port := envInt("PORT", 8080)
	writeTimeoutMs := envInt("SSE_WRITE_TIMEOUT_MS", 0)
	tickMs := envInt("SSE_TICK_MS", 1000)
	xaccel := os.Getenv("SSE_XACCEL") != "off"

	hub := sse.NewHub(envInt("SSE_QUEUE", 16), envInt("SSE_MAX_DROPS", 3))
	replay := sse.NewRingBuffer(100)

	// Event generator: one tick event per interval, monotonic ID via ring.
	go func() {
		tick := time.NewTicker(time.Duration(tickMs) * time.Millisecond)
		defer tick.Stop()
		for range tick.C {
			ev := sse.Event{Name: "tick", Data: fmt.Sprintf(`{"ts":%d}`, time.Now().UnixMilli())}
			ev.ID = replay.Append(ev)
			hub.Broadcast(ev)
		}
	}()

	opts := sse.HandlerOptions{
		Heartbeat:   5 * time.Second,
		SendXAccel:  xaccel,
		Replay:      replay,
		RetryMillis: 2000,
		OnFlushError: func(err error) {
			slog.Warn("flush error — tearing down stream", "error", err)
		},
	}
	correct := sse.NewHandler(hub, opts)

	noXaccelOpts := opts
	noXaccelOpts.SendXAccel = false

	mux := http.NewServeMux()
	mux.Handle("/events", correct)
	mux.Handle("/events-no-xaccel", sse.NewHandler(hub, noXaccelOpts))
	mux.Handle("/events-naive", sse.NaiveHandler())
	mux.Handle("/gzip-naive/events", naiveGzip(correct))
	mux.Handle("/gzip-aware/events", flushAwareGzip(correct))
	mux.HandleFunc("/debug/stats", func(w http.ResponseWriter, r *http.Request) {
		stats := hub.Stats()
		stats["goroutines"] = int64(runtime.NumGoroutine())
		runtime.GC() // measure retained memory, not uncollected garbage
		var mem runtime.MemStats
		runtime.ReadMemStats(&mem)
		stats["heap_alloc_bytes"] = int64(mem.HeapAlloc)
		stats["heap_objects"] = int64(mem.HeapObjects)
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(stats)
	})
	mux.Handle("/debug/", http.DefaultServeMux) // pprof lives there
	mux.HandleFunc("/labtest/connlimit.html", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Write(connlimitPage)
	})
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte("ok"))
	})

	srv := &http.Server{
		Addr:         fmt.Sprintf(":%d", port),
		Handler:      mux,
		WriteTimeout: time.Duration(writeTimeoutMs) * time.Millisecond,
		ReadTimeout:  10 * time.Second,
	}

	go func() {
		sig := make(chan os.Signal, 1)
		signal.Notify(sig, syscall.SIGTERM, syscall.SIGINT)
		<-sig
		hub.Shutdown()
		srv.Close()
	}()

	slog.Info("listening", "port", port, "write_timeout_ms", writeTimeoutMs, "tick_ms", tickMs, "xaccel", xaccel)
	if err := srv.ListenAndServe(); err != http.ErrServerClosed {
		slog.Error("server failed", "error", err)
		os.Exit(1)
	}
}
