package lab

import (
	"context"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"syscall"
	"time"

	"example.com/go-rest-api-gin/server"
	"github.com/gin-gonic/gin"
)

type clientResult struct {
	status int
	err    error
}

const shutdownHoldMilliseconds = 700

func newShutdownRecorder(result *ShutdownResult) func(string) {
	result.HoldMilliseconds = shutdownHoldMilliseconds
	var startedAt time.Time
	return func(event string) {
		if startedAt.IsZero() {
			startedAt = time.Now()
		}
		result.Events = append(result.Events, event)
		result.Timeline = append(result.Timeline, ShutdownEvent{
			Name:      event,
			ElapsedMS: time.Since(startedAt).Milliseconds(),
		})
	}
}

func ShutdownProbe() ShutdownResult {
	gin.SetMode(gin.TestMode)
	result := ShutdownResult{}
	mark := newShutdownRecorder(&result)

	started := make(chan struct{})
	release := make(chan struct{})
	router := gin.New()
	router.GET("/slow", func(c *gin.Context) {
		close(started)
		<-release
		c.String(http.StatusOK, "slow done")
	})

	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		result.Error = err.Error()
		return result
	}

	srv := &http.Server{Handler: router}
	serveErr := make(chan error, 1)
	go func() { serveErr <- srv.Serve(listener) }()

	clientDone := make(chan clientResult, 1)
	mark("client-started")
	go func() {
		client := &http.Client{Timeout: 3 * time.Second}
		resp, err := client.Get("http://" + listener.Addr().String() + "/slow")
		if err != nil {
			clientDone <- clientResult{err: err}
			return
		}
		_, _ = io.Copy(io.Discard, resp.Body)
		_ = resp.Body.Close()
		clientDone <- clientResult{status: resp.StatusCode}
	}()

	select {
	case <-started:
		mark("handler-started")
	case <-time.After(time.Second):
		result.Error = "slow handler did not start"
		return result
	}

	shutdownDone := make(chan error, 1)
	go func() {
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		defer cancel()
		shutdownDone <- srv.Shutdown(ctx)
	}()
	mark("shutdown-started")

	time.Sleep(shutdownHoldMilliseconds * time.Millisecond)
	var shutdownErr error
	shutdownReturned := false
	select {
	case shutdownErr = <-shutdownDone:
		shutdownReturned = true
		mark("shutdown-returned-before-release")
	default:
		mark("shutdown-waiting")
	}

	close(release)
	mark("handler-released")

	client := <-clientDone
	if client.err != nil {
		result.Error = client.err.Error()
	} else {
		result.ClientStatus = client.status
		mark(fmt.Sprintf("client-status-%d", client.status))
	}

	if !shutdownReturned {
		shutdownErr = <-shutdownDone
	}
	mark("shutdown-returned")
	if shutdownErr != nil && result.Error == "" {
		result.Error = shutdownErr.Error()
	}

	select {
	case <-serveErr:
	case <-time.After(time.Second):
		if result.Error == "" {
			result.Error = "server did not stop"
		}
	}
	return result
}

func SignalShutdownProbe() ShutdownResult {
	gin.SetMode(gin.TestMode)
	result := ShutdownResult{}
	mark := newShutdownRecorder(&result)

	addr, err := freeTCPAddr()
	if err != nil {
		result.Error = err.Error()
		return result
	}

	started := make(chan struct{}, 1)
	release := make(chan struct{})
	router := gin.New()
	router.GET("/health", func(c *gin.Context) {
		c.Status(http.StatusNoContent)
	})
	router.GET("/slow", func(c *gin.Context) {
		started <- struct{}{}
		<-release
		c.String(http.StatusOK, "slow done")
	})

	runDone := make(chan error, 1)
	go func() {
		runDone <- server.RunWithGracefulShutdown(router, addr)
	}()

	if !waitForServer(addr, time.Second) {
		result.Error = "server did not start"
		return result
	}

	clientDone := make(chan clientResult, 1)
	mark("client-started")
	go func() {
		client := &http.Client{Timeout: 3 * time.Second}
		resp, err := client.Get("http://" + addr + "/slow")
		if err != nil {
			clientDone <- clientResult{err: err}
			return
		}
		_, _ = io.Copy(io.Discard, resp.Body)
		_ = resp.Body.Close()
		clientDone <- clientResult{status: resp.StatusCode}
	}()

	select {
	case <-started:
		mark("handler-started")
	case <-time.After(time.Second):
		result.Error = "slow handler did not start"
		return result
	}

	process, err := os.FindProcess(os.Getpid())
	if err != nil {
		result.Error = err.Error()
		return result
	}
	if err := process.Signal(syscall.SIGTERM); err != nil {
		result.Error = err.Error()
		return result
	}
	mark("sigterm-sent")

	time.Sleep(shutdownHoldMilliseconds * time.Millisecond)
	var runErr error
	runReturned := false
	select {
	case runErr = <-runDone:
		runReturned = true
		mark("shutdown-returned-before-release")
	default:
		mark("shutdown-waiting")
	}

	close(release)
	mark("handler-released")

	select {
	case client := <-clientDone:
		if client.err != nil {
			result.Error = client.err.Error()
		} else {
			result.ClientStatus = client.status
			mark(fmt.Sprintf("client-status-%d", client.status))
		}
	case <-time.After(3 * time.Second):
		result.Error = "client did not finish"
	}

	if !runReturned {
		select {
		case runErr = <-runDone:
		case <-time.After(3 * time.Second):
			if result.Error == "" {
				result.Error = "graceful shutdown did not return"
			}
		}
	}
	mark("shutdown-returned")
	if runErr != nil && result.Error == "" {
		result.Error = runErr.Error()
	}
	return result
}

func freeTCPAddr() (string, error) {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return "", err
	}
	addr := listener.Addr().String()
	if err := listener.Close(); err != nil {
		return "", err
	}
	return addr, nil
}

func waitForServer(addr string, timeout time.Duration) bool {
	deadline := time.Now().Add(timeout)
	for time.Now().Before(deadline) {
		conn, err := net.DialTimeout("tcp", addr, 20*time.Millisecond)
		if err == nil {
			_ = conn.Close()
			return true
		}
		time.Sleep(5 * time.Millisecond)
	}
	return false
}
