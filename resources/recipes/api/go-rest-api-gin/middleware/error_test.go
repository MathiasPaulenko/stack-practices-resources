package middleware

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/gin-gonic/gin"
)

func TestErrorHandlerWritesAPIError(t *testing.T) {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(ErrorHandler())
	r.GET("/error", func(c *gin.Context) {
		c.Error(&APIError{Code: "not_found", Message: "user not found", Status: http.StatusNotFound})
	})

	w := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/error", nil)
	r.ServeHTTP(w, req)

	if w.Code != http.StatusNotFound {
		t.Fatalf("expected 404, got %d: %s", w.Code, w.Body.String())
	}
	if !strings.Contains(w.Body.String(), "not_found") || !strings.Contains(w.Body.String(), "user not found") {
		t.Fatalf("expected APIError body, got %s", w.Body.String())
	}
}

func TestErrorHandlerDoesNotOverwriteWrittenResponse(t *testing.T) {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(ErrorHandler())
	r.GET("/error", func(c *gin.Context) {
		c.JSON(http.StatusOK, gin.H{"status": "written"})
		c.Error(&APIError{Code: "internal_error", Message: "too late", Status: http.StatusInternalServerError})
	})

	w := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/error", nil)
	r.ServeHTTP(w, req)

	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d: %s", w.Code, w.Body.String())
	}
	if !strings.Contains(w.Body.String(), "written") {
		t.Fatalf("expected original body, got %s", w.Body.String())
	}
}
