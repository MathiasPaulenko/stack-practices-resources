package lab

import (
	"io"
	"net/http"
	"net/http/httptest"
	"strings"

	"github.com/gin-gonic/gin"
)

func HTTPMatrix(router *gin.Engine, validToken string) []HTTPResult {
	return []HTTPResult{
		performHTTP(router, "health-no-token", http.MethodGet, "/health", "", ""),
		performHTTP(router, "protected-no-token", http.MethodGet, "/api/v1/users", "", ""),
		performHTTP(router, "protected-wrong-scheme", http.MethodGet, "/api/v1/users", "Token "+validToken, ""),
		performHTTP(router, "protected-invalid-token", http.MethodGet, "/api/v1/users", "Bearer wrong-token", ""),
		performHTTP(router, "protected-valid-token", http.MethodGet, "/api/v1/users", "Bearer "+validToken, ""),
		performHTTP(router, "create-malformed-json", http.MethodPost, "/api/v1/users", "Bearer "+validToken, `{"name":`),
		performHTTP(router, "create-invalid-fields", http.MethodPost, "/api/v1/users", "Bearer "+validToken, `{"name":"a","email":"not-an-email","age":200}`),
		performHTTP(router, "create-valid", http.MethodPost, "/api/v1/users", "Bearer "+validToken, `{"name":"alice","email":"alice@example.com","age":30}`),
	}
}

func performHTTP(router *gin.Engine, name, method, path, authorization, body string) HTTPResult {
	w := httptest.NewRecorder()
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	if body != "" {
		req.Header.Set("Content-Type", "application/json")
	}
	if authorization != "" {
		req.Header.Set("Authorization", authorization)
	}
	requestID := "req-" + name
	req.Header.Set("X-Request-ID", requestID)

	router.ServeHTTP(w, req)
	res := w.Result()
	defer res.Body.Close()
	responseBody, _ := io.ReadAll(res.Body)

	return HTTPResult{
		Name:          name,
		Method:        method,
		Path:          path,
		Authorization: authorization,
		RequestBody:   body,
		Status:        res.StatusCode,
		Body:          string(responseBody),
		RequestID:     res.Header.Get("X-Request-ID"),
		Location:      res.Header.Get("Location"),
	}
}
