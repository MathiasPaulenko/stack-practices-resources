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

func ShutdownProbe() ShutdownResult {
	gin.SetMode(gin.TestMode)
	result := ShutdownResult{}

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
	go func() {
		client := &http.Client{Timeout: 3 * time.Second}
		resp, err := client.Get("http://" + listener.Addr().String() + "/slow")
		if err != nil {
			clientDone <- clientResult{err: err}
			return
		}
		defer resp.Body.Close()
		_, _ = io.Copy(io.Discard, resp.Body)
		clientDone <- clientResult{status: resp.StatusCode}
	}()

	select {
	case <-started:
		result.Events = append(result.Events, "handler-started")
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
	result.Events = append(result.Events, "shutdown-started")

	time.Sleep(50 * time.Millisecond)
	var shutdownErr error
	shutdownReturned := false
	select {
	case shutdownErr = <-shutdownDone:
		shutdownReturned = true
		result.Events = append(result.Events, "shutdown-returned-before-release")
	default:
		result.Events = append(result.Events, "shutdown-waiting")
	}

	close(release)
	result.Events = append(result.Events, "handler-released")

	client := <-clientDone
	if client.err != nil {
		result.Error = client.err.Error()
	} else {
		result.ClientStatus = client.status
		result.Events = append(result.Events, fmt.Sprintf("client-status-%d", client.status))
	}

	if !shutdownReturned {
		shutdownErr = <-shutdownDone
	}
	result.Events = append(result.Events, "shutdown-returned")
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
