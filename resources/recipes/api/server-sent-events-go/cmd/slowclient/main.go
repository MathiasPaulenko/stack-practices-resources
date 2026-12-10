// slowclient demonstrates the slow-consumer failure mode over a real network:
// it shrinks its TCP receive buffer, reads a couple of events, then stops
// reading while keeping the connection open. Kernel buffers fill, the
// server-side write blocks, the per-client queue fills, and the hub's
// eviction policy should kick in. We measure server stats before/during/after.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"net"
	"net/http"
	"os"
	"syscall"
	"time"
)

type stats struct {
	Goroutines int64 `json:"goroutines"`
	Clients    int64 `json:"clients"`
	Drops      int64 `json:"drops"`
	Evictions  int64 `json:"evictions"`
	Broadcasts int64 `json:"broadcasts"`
}

type sample struct {
	TMs       int64 `json:"t_ms"`
	Clients   int64 `json:"clients"`
	Drops     int64 `json:"drops"`
	Evictions int64 `json:"evictions"`
}

type result struct {
	Label           string   `json:"label"`
	URL             string   `json:"url"`
	Rcvbuf          int      `json:"rcvbuf_bytes"`
	ReadBytes       int      `json:"read_bytes_before_stalling"`
	ConnClosedByMs  int64    `json:"conn_closed_by_ms"`
	CloseErr        string   `json:"close_error,omitempty"`
	Samples         []sample `json:"samples"`
	MeasuredOn      string   `json:"measured_on"`
}

func readStats(url string) (stats, error) {
	var s stats
	resp, err := http.Get(url)
	if err != nil {
		return s, err
	}
	defer resp.Body.Close()
	return s, json.NewDecoder(resp.Body).Decode(&s)
}

func main() {
	url := flag.String("url", "", "SSE endpoint")
	statsURL := flag.String("stats-url", "", "server /debug/stats URL")
	dur := flag.Duration("duration", 40*time.Second, "how long to observe")
	rcvbuf := flag.Int("rcvbuf", 2048, "SO_RCVBUF for the client socket")
	label := flag.String("label", "slow-consumer", "scenario label")
	out := flag.String("out", "", "write JSON result to this file")
	flag.Parse()

	start := time.Now()
	res := result{Label: *label, URL: *url, Rcvbuf: *rcvbuf, MeasuredOn: time.Now().UTC().Format("2006-01-02")}

	dialer := &net.Dialer{
		Timeout: 5 * time.Second,
		Control: func(network, address string, c syscall.RawConn) error {
			var serr error
			err := c.Control(func(fd uintptr) {
				serr = syscall.SetsockoptInt(int(fd), syscall.SOL_SOCKET, syscall.SO_RCVBUF, *rcvbuf)
			})
			if err != nil {
				return err
			}
			return serr
		},
	}
	transport := &http.Transport{DialContext: dialer.DialContext}
	client := &http.Client{Transport: transport, Timeout: 0}

	req, _ := http.NewRequest(http.MethodGet, *url, nil)
	resp, err := client.Do(req)
	if err != nil {
		fmt.Fprintln(os.Stderr, "connect:", err)
		os.Exit(1)
	}
	defer resp.Body.Close()

	// Read events for two seconds, then stall: stop reading entirely.
	buf := make([]byte, 4096)
	readTotal := 0
	stallAt := start.Add(2 * time.Second)
	for time.Now().Before(stallAt) {
		n, err := resp.Body.Read(buf)
		readTotal += n
		if err != nil {
			break
		}
	}
	res.ReadBytes = readTotal

	// No client-side watchdog: reading would drain the stream we are trying
	// to stall. Server-side stats are the evidence; at the end we probe the
	// connection state with a single read.
	end := start.Add(*dur)
	for time.Now().Before(end) {
		s, err := readStats(*statsURL)
		if err == nil {
			res.Samples = append(res.Samples, sample{
				TMs:       time.Since(start).Milliseconds(),
				Clients:   s.Clients,
				Drops:     s.Drops,
				Evictions: s.Evictions,
			})
		}
		time.Sleep(2 * time.Second)
	}

	// Final probe: is the connection still open?
	probe := make(chan error, 1)
	go func() {
		buf := make([]byte, 1)
		_, err := resp.Body.Read(buf)
		probe <- err
	}()
	select {
	case perr := <-probe:
		if perr != nil {
			// EOF or reset: the server cut the connection. Note: this is
			// the time we noticed, not the time it happened.
			res.ConnClosedByMs = time.Since(start).Milliseconds()
			res.CloseErr = perr.Error()
		}
		// perr == nil means data was still readable: connection open.
	case <-time.After(3 * time.Second):
		// still open — the server never cut us off
	}
	data, _ := json.MarshalIndent(res, "", "  ")
	if *out != "" {
		os.WriteFile(*out, data, 0o644)
	}
	fmt.Printf("%-22s read=%dB then stalled; closed_by=%dms err=%s samples=%d\n",
		*label, readTotal, res.ConnClosedByMs, res.CloseErr, len(res.Samples))
	for _, smp := range res.Samples {
		fmt.Printf("  t=%6dms clients=%d drops=%d evictions=%d\n", smp.TMs, smp.Clients, smp.Drops, smp.Evictions)
	}
}
