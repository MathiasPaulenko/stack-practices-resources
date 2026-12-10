// measure connects to an SSE endpoint and records when bytes actually arrive,
// in milliseconds relative to connection start. It proves whether a stream is
// incremental (events trickle in) or buffered (nothing, then a burst — or
// nothing at all).
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"time"
)

type read struct {
	Ms      int64  `json:"ms"`
	Preview string `json:"preview,omitempty"`
	Bytes   int    `json:"bytes"`
}

type result struct {
	Label       string `json:"label"`
	URL         string `json:"url"`
	Encoding    string `json:"encoding"`
	DurationMs  int64  `json:"duration_ms"`
	FirstByteMs int64  `json:"first_byte_ms"`
	TotalBytes  int    `json:"total_bytes"`
	Reads       []read `json:"reads"`
	EndReason   string `json:"end_reason"`
	MeasuredOn  string `json:"measured_on"`
	EndMs       int64  `json:"end_ms"`
	Error       string `json:"error,omitempty"`
}

func main() {
	url := flag.String("url", "", "target URL")
	label := flag.String("label", "", "scenario label")
	dur := flag.Duration("duration", 20*time.Second, "how long to listen")
	encoding := flag.String("encoding", "identity", "Accept-Encoding header value")
	lastID := flag.String("last-event-id", "", "Last-Event-ID header value for replay tests")
	out := flag.String("out", "", "write JSON result to this file")
	flag.Parse()

	res := result{Label: *label, URL: *url, Encoding: *encoding, MeasuredOn: time.Now().UTC().Format("2006-01-02")}
	start := time.Now()

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	// Watchdog: when the measurement window closes we cancel the request,
	// because a broken stream means Read blocks forever with zero bytes —
	// and "zero bytes arrived" is exactly what we are measuring.
	go func() {
		time.Sleep(*dur)
		cancel()
	}()

	req, err := http.NewRequestWithContext(ctx, http.MethodGet, *url, nil)
	if err != nil {
		res.Error = err.Error()
		writeOut(*out, res)
		os.Exit(1)
	}
	// Set the header manually so the Go transport does not transparently
	// decompress: we measure wire bytes, not decoded frames.
	req.Header.Set("Accept-Encoding", *encoding)
	if *lastID != "" {
		req.Header.Set("Last-Event-ID", *lastID)
	}
	req.Header.Set("Accept", "text/event-stream")

	client := &http.Client{Timeout: 0} // streaming: no global timeout
	resp, err := client.Do(req)
	if err != nil {
		res.Error = fmt.Sprintf("connect: %v", err)
		res.EndMs = time.Since(start).Milliseconds()
		res.EndReason = "connect_error"
		writeOut(*out, res)
		fmt.Printf("%-28s CONNECT ERROR after %dms\n", *label, res.EndMs)
		return
	}
	defer resp.Body.Close()

	buf := make([]byte, 512)
	firstByte := int64(-1)
	for {
		n, err := resp.Body.Read(buf)
		if n > 0 {
			ms := time.Since(start).Milliseconds()
			if firstByte < 0 {
				firstByte = ms
			}
			preview := string(buf[:n])
			if len(preview) > 200 {
				preview = preview[:200]
			}
			res.Reads = append(res.Reads, read{Ms: ms, Bytes: n, Preview: preview})
			res.TotalBytes += n
		}
		if err != nil {
			res.EndMs = time.Since(start).Milliseconds()
			if err == io.EOF {
				res.EndReason = "eof"
			} else if ctx.Err() != nil {
				// our own watchdog ended the window
				res.EndReason = "window_end"
			} else {
				res.EndReason = "error"
				res.Error = err.Error()
			}
			break
		}
	}
	if res.EndReason == "" {
		res.EndReason = "window_end"
		res.EndMs = time.Since(start).Milliseconds()
	}
	res.FirstByteMs = firstByte
	res.DurationMs = time.Since(start).Milliseconds()

	writeOut(*out, res)

	// Human summary for the lab log.
	pattern := "INCREMENTAL"
	switch {
	case firstByte < 0:
		pattern = "NOTHING ARRIVED"
	case len(res.Reads) <= 2 && res.TotalBytes > 0:
		pattern = "BURST"
	}
	fmt.Printf("%-28s first_byte=%dms total=%dB reads=%d end=%s@%dms pattern=%s\n",
		*label, firstByte, res.TotalBytes, len(res.Reads), res.EndReason, res.EndMs, pattern)
}

func writeOut(path string, res result) {
	data, _ := json.MarshalIndent(res, "", "  ")
	if path != "" {
		if err := os.WriteFile(path, data, 0o644); err != nil {
			fmt.Fprintln(os.Stderr, "write result:", err)
		}
	}
}
