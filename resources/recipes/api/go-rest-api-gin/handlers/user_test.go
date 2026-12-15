package handlers

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"example.com/go-rest-api-gin/middleware"
	"github.com/gin-gonic/gin"
)

func setupRouter() *gin.Engine {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(middleware.ErrorHandler())
	r.POST("/users", CreateUser)
	return r
}

func postUser(body string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodPost, "/users", strings.NewReader(body))
	req.Header.Set("Content-Type", "application/json")
	setupRouter().ServeHTTP(w, req)
	return w
}

func TestCreateUser(t *testing.T) {
	w := postUser(`{"name":"alice","email":"alice@example.com","age":30}`)
	if w.Code != http.StatusCreated {
		t.Fatalf("expected 201, got %d: %s", w.Code, w.Body.String())
	}
	if !strings.Contains(w.Body.String(), "alice@example.com") {
		t.Fatalf("expected created user, got %s", w.Body.String())
	}
	if location := w.Header().Get("Location"); location != "/api/v1/users/1" {
		t.Fatalf("expected Location /api/v1/users/1, got %q", location)
	}
}

func TestCreateUserValidationErrorIsStable(t *testing.T) {
	w := postUser(`{"name":"a","email":"not-an-email","age":200}`)
	if w.Code != http.StatusBadRequest {
		t.Fatalf("expected 400, got %d: %s", w.Code, w.Body.String())
	}
	if !strings.Contains(w.Body.String(), "validation_failed") {
		t.Fatalf("expected validation_failed response, got %s", w.Body.String())
	}
	if strings.Contains(w.Body.String(), "validation error") || strings.Contains(w.Body.String(), "FieldError") {
		t.Fatalf("response leaks validator internals: %s", w.Body.String())
	}
}

func TestCreateUserMalformedJSON(t *testing.T) {
	w := postUser(`{"name":`)
	if w.Code != http.StatusBadRequest {
		t.Fatalf("expected 400, got %d: %s", w.Code, w.Body.String())
	}
	if !strings.Contains(w.Body.String(), "invalid_json") {
		t.Fatalf("expected invalid_json response, got %s", w.Body.String())
	}
}
