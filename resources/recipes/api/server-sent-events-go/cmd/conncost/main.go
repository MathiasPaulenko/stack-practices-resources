// conncost measures what one idle SSE connection costs the server: it opens
// growing batches of concurrent connections to the correct handler, samples
// /debug/stats at each level, and derives per-connection goroutine and heap
// cost. This is the number capacity planning actually needs.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"net/http"
	"os"
	"time"
)

type stats struct {
	Goroutines int64 `json:"goroutines"`
	HeapBytes  int64 `json:"heap_alloc_bytes"`
	Clients    int64 `json:"clients"`
}

type level struct {
	Connections      int     `json:"connections"`
	GoroutinesTotal  int64   `json:"goroutines_total"`
	GoroutinesDelta  int64   `json:"goroutines_delta"`
	HeapBytesTotal   int64   `json:"heap_bytes_total"`
	HeapBytesDelta   int64   `json:"heap_bytes_delta"`
	HeapPerConnBytes float64 `json:"heap_per_conn_bytes"`
	ClientsReported  int64   `json:"clients_reported"`
}

type result struct {
	Label      string  `json:"label"`
	URL        string  `json:"url"`
	HoldMs     int     `json:"hold_ms"`
	Baseline   stats   `json:"baseline"`
	Levels     []level `json:"levels"`
	MeasuredOn string  `json:"measured_on"`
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
	url := flag.String("url", "", "SSE endpoint to connect to")
	statsURL := flag.String("stats-url", "", "server /debug/stats URL")
	counts := flag.String("counts", "100,500,1000,2000", "comma-separated concurrency levels")
	hold := flag.Duration("hold", 4*time.Second, "time to hold each level before sampling")
	settle := flag.Duration("settle", 4*time.Second, "time to wait for cleanup between levels")
	label := flag.String("label", "connection-cost", "scenario label")
	out := flag.String("out", "", "write JSON result to this file")
	flag.Parse()

	var parsed []int
	for _, c := range splitComma(*counts) {
		var n int
		if _, err := fmt.Sscanf(c, "%d", &n); err == nil && n > 0 {
			parsed = append(parsed, n)
		}
	}
	if len(parsed) == 0 {
		fmt.Fprintln(os.Stderr, "no valid levels")
		os.Exit(2)
	}

	res := result{Label: *label, URL: *url, HoldMs: int(hold.Milliseconds()), MeasuredOn: time.Now().UTC().Format(time.RFC3339)}

	baseline, err := readStats(*statsURL)
	if err != nil {
		fmt.Fprintln(os.Stderr, "baseline stats:", err)
		os.Exit(1)
	}
	res.Baseline = baseline
	fmt.Printf("baseline: goroutines=%d heap=%d\n", baseline.Goroutines, baseline.HeapBytes)

	for _, n := range parsed {
		ctx, cancel := context.WithCancel(context.Background())
		var established = make(chan struct{}, n)
		for i := 0; i < n; i++ {
			go func() {
				req, err := http.NewRequestWithContext(ctx, http.MethodGet, *url, nil)
				if err != nil {
					return
				}
				resp, err := http.DefaultTransport.RoundTrip(req)
				if err != nil {
					return
				}
				defer resp.Body.Close()
				established <- struct{}{}
				// read until the level is cancelled; keeps the connection hot
				buf := make([]byte, 4096)
				for {
					if _, err := resp.Body.Read(buf); err != nil {
						return
					}
				}
			}()
		}
		// wait for every connection to report established (bounded)
		deadline := time.After(15 * time.Second)
		for got := 0; got < n; {
			select {
			case <-established:
				got++
			case <-deadline:
				fmt.Printf("level %d: only %d/%d established\n", n, got, n)
				goto measure
			}
		}
	measure:
		time.Sleep(*hold)
		st, err := readStats(*statsURL)
		if err != nil {
			fmt.Fprintln(os.Stderr, "stats at level:", err)
			cancel()
			continue
		}
		lv := level{
			Connections:     n,
			GoroutinesTotal: st.Goroutines,
			GoroutinesDelta: st.Goroutines - baseline.Goroutines,
			HeapBytesTotal:  st.HeapBytes,
			HeapBytesDelta:  st.HeapBytes - baseline.HeapBytes,
			ClientsReported: st.Clients,
		}
		if n > 0 {
			lv.HeapPerConnBytes = float64(lv.HeapBytesDelta) / float64(n)
		}
		res.Levels = append(res.Levels, lv)
		fmt.Printf("level %d: goroutines=%d (+%d) heap=%d (+%d, %.0f B/conn) clients=%d\n",
			n, st.Goroutines, lv.GoroutinesDelta, st.HeapBytes, lv.HeapBytesDelta, lv.HeapPerConnBytes, st.Clients)
		cancel()
		time.Sleep(*settle)
	}

	if *out != "" {
		data, err := json.MarshalIndent(res, "", "  ")
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		if err := os.WriteFile(*out, data, 0o644); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		fmt.Println("wrote", *out)
	}
}

func splitComma(s string) []string {
	var out []string
	cur := ""
	for _, r := range s {
		if r == ',' {
			out = append(out, cur)
			cur = ""
			continue
		}
		cur += string(r)
	}
	if cur != "" {
		out = append(out, cur)
	}
	return out
}
