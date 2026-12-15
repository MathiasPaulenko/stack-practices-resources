package server

import (
	"testing"
	"time"

	"github.com/gin-gonic/gin"
)

func TestNewSetsServerTimeouts(t *testing.T) {
	gin.SetMode(gin.TestMode)
	srv := New(gin.New(), ":0")
	if srv.ReadHeaderTimeout != 5*time.Second {
		t.Fatalf("expected ReadHeaderTimeout 5s, got %s", srv.ReadHeaderTimeout)
	}
	if srv.ReadTimeout != 10*time.Second {
		t.Fatalf("expected ReadTimeout 10s, got %s", srv.ReadTimeout)
	}
	if srv.WriteTimeout != 10*time.Second {
		t.Fatalf("expected WriteTimeout 10s, got %s", srv.WriteTimeout)
	}
	if srv.IdleTimeout != 60*time.Second {
		t.Fatalf("expected IdleTimeout 60s, got %s", srv.IdleTimeout)
	}
}
