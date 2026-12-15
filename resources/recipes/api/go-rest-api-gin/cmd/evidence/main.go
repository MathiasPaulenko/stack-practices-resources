package main

import (
	"encoding/json"
	"fmt"
	"io"
	"log/slog"
	"os"
	"path/filepath"
	"runtime"
	"runtime/debug"
	"strings"

	"example.com/go-rest-api-gin/app"
	"example.com/go-rest-api-gin/lab"
	"github.com/gin-gonic/gin"
)

func main() {
	gin.SetMode(gin.TestMode)
	logger := slog.New(slog.NewJSONHandler(io.Discard, nil))
	router := app.NewRouter(logger, "demo-token")

	evidence := lab.Evidence{
		GoVersion:        runtime.Version(),
		GinVersion:       ginVersion(),
		Middleware:       lab.MiddlewareMatrix(),
		LoggerComparison: lab.LoggerComparison(),
		HTTP:             lab.HTTPMatrix(router, "demo-token"),
		Shutdown:         shutdownEvidence(),
	}

	if err := os.MkdirAll("evidence", 0o755); err != nil {
		fatal(err)
	}
	writeJSON(filepath.Join("evidence", "results.json"), evidence)
	writeJSON(filepath.Join("evidence", "middleware-matrix.json"), evidence.Middleware)
	writeText(filepath.Join("evidence", "middleware-matrix.md"), middlewareMarkdown(evidence))
	writeText(filepath.Join("evidence", "http-transcript.txt"), httpTranscript(evidence))
	writeText(filepath.Join("evidence", "logger-comparison.txt"), loggerTranscript(evidence))
	writeText(filepath.Join("evidence", "shutdown-output.txt"), shutdownTranscript(evidence))
	writeText(filepath.Join("evidence", "summary.txt"), summary(evidence))
	writeEvidenceVisuals(evidence)
}

func shutdownEvidence() lab.ShutdownResult {
	if runtime.GOOS == "windows" {
		return lab.ShutdownProbe()
	}
	return lab.SignalShutdownProbe()
}

func ginVersion() string {
	info, ok := debug.ReadBuildInfo()
	if !ok {
		return "unknown"
	}
	for _, dep := range info.Deps {
		if dep.Path == "github.com/gin-gonic/gin" {
			return dep.Version
		}
	}
	return "unknown"
}

func writeJSON(path string, value any) {
	file, err := os.Create(path)
	if err != nil {
		fatal(err)
	}
	encoder := json.NewEncoder(file)
	encoder.SetEscapeHTML(false)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(value); err != nil {
		_ = file.Close()
		fatal(err)
	}
	if err := file.Close(); err != nil {
		fatal(err)
	}
}

func writeText(path, content string) {
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		fatal(err)
	}
}

func middlewareMarkdown(evidence lab.Evidence) string {
	var b strings.Builder
	fmt.Fprintf(&b, "go=%s gin=%s\n\n", evidence.GoVersion, evidence.GinVersion)
	b.WriteString("| Case | Status | Body | Observed events |\n")
	b.WriteString("| --- | ---: | --- | --- |\n")
	for _, row := range evidence.Middleware {
		fmt.Fprintf(&b, "| `%s` | %d | `%s` | `%s` |\n", row.Name, row.Status, row.Body, strings.Join(row.Events, ", "))
	}
	return b.String()
}

func httpTranscript(evidence lab.Evidence) string {
	var b strings.Builder
	fmt.Fprintf(&b, "go=%s gin=%s\n\n", evidence.GoVersion, evidence.GinVersion)
	for _, row := range evidence.HTTP {
		fmt.Fprintf(&b, "%s\n%s %s\n", row.Name, row.Method, row.Path)
		if row.Authorization != "" {
			fmt.Fprintf(&b, "authorization=%s\n", row.Authorization)
		}
		if row.RequestBody != "" {
			fmt.Fprintf(&b, "request_body=%s\n", row.RequestBody)
		}
		fmt.Fprintf(&b, "status=%d\nx-request-id=%s\n", row.Status, row.RequestID)
		if row.Location != "" {
			fmt.Fprintf(&b, "location=%s\n", row.Location)
		}
		fmt.Fprintf(&b, "response_body=%s\n\n", row.Body)
	}
	return b.String()
}

func loggerTranscript(evidence lab.Evidence) string {
	var b strings.Builder
	fmt.Fprintf(&b, "go=%s gin=%s\n\n", evidence.GoVersion, evidence.GinVersion)
	for _, row := range evidence.LoggerComparison {
		fmt.Fprintf(&b, "%s: %d log line(s) for one request\n", row.Setup, row.LogLines)
	}
	return b.String()
}

func shutdownTranscript(evidence lab.Evidence) string {
	var b strings.Builder
	fmt.Fprintf(&b, "go=%s gin=%s hold_ms=%d\n\n", evidence.GoVersion, evidence.GinVersion, evidence.Shutdown.HoldMilliseconds)
	if len(evidence.Shutdown.Timeline) > 0 {
		for _, event := range evidence.Shutdown.Timeline {
			fmt.Fprintf(&b, "%s elapsed_ms=%d\n", event.Name, event.ElapsedMS)
		}
	} else {
		for _, event := range evidence.Shutdown.Events {
			fmt.Fprintf(&b, "%s\n", event)
		}
	}
	fmt.Fprintf(&b, "client_status=%d\n", evidence.Shutdown.ClientStatus)
	if evidence.Shutdown.Error != "" {
		fmt.Fprintf(&b, "error=%s\n", evidence.Shutdown.Error)
	}
	return b.String()
}

func summary(evidence lab.Evidence) string {
	var b strings.Builder
	fmt.Fprintf(&b, "go=%s gin=%s\n\n", evidence.GoVersion, evidence.GinVersion)

	b.WriteString("Middleware flow\n")
	for _, row := range evidence.Middleware {
		fmt.Fprintf(&b, "%s | status=%d | body=%q", row.Name, row.Status, row.Body)
		if len(row.Events) > 0 {
			fmt.Fprintf(&b, " | events=%s", strings.Join(row.Events, ","))
		}
		b.WriteByte('\n')
	}

	b.WriteString("\nHTTP contract\n")
	for _, row := range evidence.HTTP {
		fmt.Fprintf(&b, "%s | %s %s | status=%d | request_id=%s | body=%s\n", row.Name, row.Method, row.Path, row.Status, row.RequestID, row.Body)
	}

	b.WriteString("\nLogger comparison\n")
	for _, row := range evidence.LoggerComparison {
		fmt.Fprintf(&b, "%s | lines=%d\n", row.Setup, row.LogLines)
	}

	fmt.Fprintf(&b, "\nShutdown\nhold_ms=%d\nevents=%s\nclient_status=%d\n", evidence.Shutdown.HoldMilliseconds, strings.Join(evidence.Shutdown.Events, ","), evidence.Shutdown.ClientStatus)
	for _, event := range evidence.Shutdown.Timeline {
		fmt.Fprintf(&b, "%s elapsed_ms=%d\n", event.Name, event.ElapsedMS)
	}
	if evidence.Shutdown.Error != "" {
		fmt.Fprintf(&b, "error=%s\n", evidence.Shutdown.Error)
	}
	return b.String()
}

func fatal(err error) {
	fmt.Fprintln(os.Stderr, err)
	os.Exit(1)
}
