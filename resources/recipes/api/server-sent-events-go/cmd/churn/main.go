// churn hammers an SSE endpoint with connect/disconnect cycles and reads the
// server's /debug/stats before and after. It measures whether goroutines and
// subscriptions are actually cleaned up when clients walk away.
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
	Goroutines   int64 `json:"goroutines"`
	HeapBytes    int64 `json:"heap_alloc_bytes"`
	Clients      int64 `json:"clients"`
	Subscribes   int64 `json:"subscribes"`
	Unsubscribes int64 `json:"unsubscribes"`
}

type result struct {
	Label            string `json:"label"`
	URL              string `json:"url"`
	Cycles           int    `json:"cycles"`
	GoroutinesBefore int64  `json:"goroutines_before"`
	GoroutinesAfter  int64  `json:"goroutines_after"`
	HeapBefore       int64  `json:"heap_bytes_before"`
	HeapAfter        int64  `json:"heap_bytes_after"`
	ClientsAfter     int64  `json:"clients_after"`
	Subscribes       int64  `json:"subscribes"`
	Unsubscribes     int64  `json:"unsubscribes"`
	MeasuredOn       string `json:"measured_on"`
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
	url := flag.String("url", "", "SSE endpoint to churn")
	statsURL := flag.String("stats-url", "", "server /debug/stats URL")
	cycles := flag.Int("cycles", 50, "connect/disconnect cycles")
	label := flag.String("label", "churn", "scenario label")
	out := flag.String("out", "", "write JSON result to this file")
	settle := flag.Duration("settle", 3*time.Second, "time to wait for cleanup before final stats")
	flag.Parse()

	before, err := readStats(*statsURL)
	if err != nil {
		fmt.Fprintln(os.Stderr, "stats before:", err)
		os.Exit(1)
	}

	for i := 0; i < *cycles; i++ {
		ctx, cancel := context.WithCancel(context.Background())
		req, _ := http.NewRequestWithContext(ctx, http.MethodGet, *url, nil)
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			cancel()
			continue
		}
		// Read a little so the handler is fully inside its loop, then walk away.
		buf := make([]byte, 64)
		resp.Body.Read(buf)
		resp.Body.Close()
		cancel()
	}

	time.Sleep(*settle)
	after, err := readStats(*statsURL)
	if err != nil {
		fmt.Fprintln(os.Stderr, "stats after:", err)
		os.Exit(1)
	}

	res := result{
		Label:            *label,
		URL:              *url,
		Cycles:           *cycles,
		GoroutinesBefore: before.Goroutines,
		GoroutinesAfter:  after.Goroutines,
		HeapBefore:       before.HeapBytes,
		HeapAfter:        after.HeapBytes,
		ClientsAfter:     after.Clients,
		Subscribes:       after.Subscribes,
		Unsubscribes:     after.Unsubscribes,
		MeasuredOn:       time.Now().UTC().Format("2006-01-02"),
	}
	data, _ := json.MarshalIndent(res, "", "  ")
	if *out != "" {
		os.WriteFile(*out, data, 0o644)
	}
	fmt.Printf("%-22s cycles=%d goroutines %d->%d clients_after=%d subs=%d unsubs=%d\n",
		*label, *cycles, before.Goroutines, after.Goroutines, after.Clients, after.Subscribes, after.Unsubscribes)
}
