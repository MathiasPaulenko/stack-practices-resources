package middleware

import (
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/gin-gonic/gin"
)

func exerciseRequestID(header string) *httptest.ResponseRecorder {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(RequestID())
	r.GET("/ping", func(c *gin.Context) {
		c.String(http.StatusOK, "ok")
	})

	w := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/ping", nil)
	if header != "" {
		req.Header.Set("X-Request-ID", header)
	}
	r.ServeHTTP(w, req)
	return w
}

func TestRequestIDReusesSafeClientValue(t *testing.T) {
	w := exerciseRequestID("client-request-1")
	if got := w.Header().Get("X-Request-ID"); got != "client-request-1" {
		t.Fatalf("expected client request ID, got %q", got)
	}
}

func TestRequestIDReplacesUnsafeClientValue(t *testing.T) {
	w := exerciseRequestID("bad id with spaces")
	got := w.Header().Get("X-Request-ID")
	if got == "" || got == "bad id with spaces" {
		t.Fatalf("expected generated request ID, got %q", got)
	}
}

func TestRequestIDGeneratesMissingValue(t *testing.T) {
	w := exerciseRequestID("")
	if got := w.Header().Get("X-Request-ID"); got == "" {
		t.Fatal("expected generated request ID")
	}
}
