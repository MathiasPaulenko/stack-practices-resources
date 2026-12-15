package main

import (
	"reflect"
	"runtime"
	"strings"
	"testing"

	"example.com/go-rest-api-gin/lab"
)

func middlewareResult(name string) lab.MiddlewareResult {
	for _, result := range lab.MiddlewareMatrix() {
		if result.Name == name {
			return result
		}
	}
	return lab.MiddlewareResult{}
}

func TestNoNextStillRunsHandlerWithoutWrappingIt(t *testing.T) {
	result := middlewareResult("no-next")
	want := []string{"middleware-before", "middleware-end", "handler"}
	if !reflect.DeepEqual(result.Events, want) {
		t.Fatalf("expected events %v, got %v", want, result.Events)
	}
	if result.Status != 200 || result.Body != "ok" {
		t.Fatalf("expected 200/ok, got %d/%q", result.Status, result.Body)
	}
}

func TestNextWrapsDownstreamHandlers(t *testing.T) {
	result := middlewareResult("with-next")
	want := []string{"middleware-before", "handler", "middleware-after"}
	if !reflect.DeepEqual(result.Events, want) {
		t.Fatalf("expected events %v, got %v", want, result.Events)
	}
}

func TestAbortDoesNotStopCurrentMiddleware(t *testing.T) {
	result := middlewareResult("abort-no-return")
	want := []string{"middleware-before-abort", "middleware-after-abort"}
	if !reflect.DeepEqual(result.Events, want) {
		t.Fatalf("expected events %v, got %v", want, result.Events)
	}
	if result.Status != 200 || result.Body != "" {
		t.Fatalf("expected empty 200 response, got %d/%q", result.Status, result.Body)
	}
}

func TestScopeOrderUnwindsInReverse(t *testing.T) {
	result := middlewareResult("scope-order")
	want := []string{"global-before", "group-before", "route-before", "handler", "route-after", "group-after", "global-after"}
	if !reflect.DeepEqual(result.Events, want) {
		t.Fatalf("expected events %v, got %v", want, result.Events)
	}
}

func TestErrorHandlerDoesNotOverwriteWrittenResponse(t *testing.T) {
	result := middlewareResult("error-after-response")
	if result.Status != 200 || !strings.Contains(result.Body, "written") {
		t.Fatalf("expected original written response, got %d/%q", result.Status, result.Body)
	}
}

func TestLoggerComparison(t *testing.T) {
	counts := map[string]int{}
	for _, row := range lab.LoggerComparison() {
		counts[row.Setup] = row.LogLines
	}
	if counts["gin.Default plus custom logger"] != 2 {
		t.Fatalf("expected 2 log lines with gin.Default, got %d", counts["gin.Default plus custom logger"])
	}
	if counts["gin.New plus custom logger"] != 1 {
		t.Fatalf("expected 1 log line with gin.New, got %d", counts["gin.New plus custom logger"])
	}
}

func TestShutdownWaitsForInFlightRequest(t *testing.T) {
	result := lab.ShutdownProbe()
	if result.Error != "" {
		t.Fatalf("shutdown probe failed: %s", result.Error)
	}
	if result.ClientStatus != 200 {
		t.Fatalf("expected client status 200, got %d", result.ClientStatus)
	}
	joined := strings.Join(result.Events, ",")
	if !strings.Contains(joined, "shutdown-waiting") || !strings.Contains(joined, "client-status-200") {
		t.Fatalf("unexpected shutdown events: %v", result.Events)
	}
	assertShutdownTimeline(t, result)
}

func assertShutdownTimeline(t *testing.T, result lab.ShutdownResult) {
	t.Helper()
	if result.HoldMilliseconds != 700 {
		t.Fatalf("expected a 700 ms controlled hold, got %d", result.HoldMilliseconds)
	}
	if len(result.Timeline) != len(result.Events) {
		t.Fatalf("timeline/events length mismatch: %d vs %d", len(result.Timeline), len(result.Events))
	}
	if len(result.Timeline) == 0 || result.Timeline[0].Name != "client-started" || result.Timeline[0].ElapsedMS != 0 {
		t.Fatalf("timeline must start at client-started elapsed_ms=0: %+v", result.Timeline)
	}
	for i, event := range result.Timeline {
		if event.Name != result.Events[i] {
			t.Fatalf("timeline/event mismatch at %d: %s vs %s", i, event.Name, result.Events[i])
		}
		if i > 0 && event.ElapsedMS < result.Timeline[i-1].ElapsedMS {
			t.Fatalf("timeline is not monotonic: %+v", result.Timeline)
		}
		if event.Name == "shutdown-waiting" && event.ElapsedMS < 650 {
			t.Fatalf("shutdown-waiting was observed too early: %+v", result.Timeline)
		}
	}
}

func TestSignalShutdownWaitsForInFlightRequest(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("the canonical evidence environment is a Unix container")
	}
	result := lab.SignalShutdownProbe()
	if result.Error != "" {
		t.Fatalf("signal shutdown probe failed: %s", result.Error)
	}
	if result.ClientStatus != 200 {
		t.Fatalf("expected client status 200, got %d", result.ClientStatus)
	}
	joined := strings.Join(result.Events, ",")
	for _, event := range []string{"sigterm-sent", "shutdown-waiting", "client-status-200", "shutdown-returned"} {
		if !strings.Contains(joined, event) {
			t.Fatalf("expected event %s in %v", event, result.Events)
		}
	}
	assertShutdownTimeline(t, result)
}
