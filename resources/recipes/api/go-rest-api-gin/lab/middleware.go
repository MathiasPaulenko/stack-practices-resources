package lab

import (
	"bytes"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"

	"example.com/go-rest-api-gin/middleware"
	"github.com/gin-gonic/gin"
)

func MiddlewareMatrix() []MiddlewareResult {
	return append(flowMatrix(), errorMatrix()...)
}

func flowMatrix() []MiddlewareResult {
	return []MiddlewareResult{
		noNext(),
		withNext(),
		abortNoReturn(),
		abortJSONReturn(),
		scopeOrder(),
	}
}

func errorMatrix() []MiddlewareResult {
	return []MiddlewareResult{
		errorBeforeResponse(),
		errorAfterResponse(),
		errorHandlerRegisteredTooLate(),
	}
}

func exercise(name string, events *[]string, middlewareFunc gin.HandlerFunc) MiddlewareResult {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(middlewareFunc)
	r.GET("/", func(c *gin.Context) {
		*events = append(*events, "handler")
		c.String(http.StatusOK, "ok")
	})

	return perform(name, r, events)
}

func perform(name string, router *gin.Engine, events *[]string) MiddlewareResult {
	return performPath(name, router, "/", events)
}

func performPath(name string, router *gin.Engine, path string, events *[]string) MiddlewareResult {
	w := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, path, nil)
	router.ServeHTTP(w, req)

	res := w.Result()
	defer res.Body.Close()
	body, _ := io.ReadAll(res.Body)

	result := MiddlewareResult{Name: name, Status: res.StatusCode, Body: string(body)}
	if events != nil {
		result.Events = append([]string(nil), (*events)...)
	}
	return result
}

func noNext() MiddlewareResult {
	events := []string{}
	return exercise("no-next", &events, func(c *gin.Context) {
		events = append(events, "middleware-before")
		events = append(events, "middleware-end")
	})
}

func withNext() MiddlewareResult {
	events := []string{}
	return exercise("with-next", &events, func(c *gin.Context) {
		events = append(events, "middleware-before")
		c.Next()
		events = append(events, "middleware-after")
	})
}

func abortNoReturn() MiddlewareResult {
	events := []string{}
	return exercise("abort-no-return", &events, func(c *gin.Context) {
		events = append(events, "middleware-before-abort")
		c.Abort()
		events = append(events, "middleware-after-abort")
	})
}

func abortJSONReturn() MiddlewareResult {
	events := []string{}
	return exercise("abort-json-return", &events, func(c *gin.Context) {
		events = append(events, "middleware-before-abort")
		c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{
			"error": gin.H{"code": "unauthorized", "message": "missing token"},
		})
		return
	})
}

func scoped(name string, events *[]string) gin.HandlerFunc {
	return func(c *gin.Context) {
		*events = append(*events, name+"-before")
		c.Next()
		*events = append(*events, name+"-after")
	}
}

func scopeOrder() MiddlewareResult {
	gin.SetMode(gin.TestMode)
	events := []string{}
	r := gin.New()
	r.Use(scoped("global", &events))
	api := r.Group("/api")
	api.Use(scoped("group", &events))
	api.GET("/resource", scoped("route", &events), func(c *gin.Context) {
		events = append(events, "handler")
		c.String(http.StatusOK, "ok")
	})

	return performPath("scope-order", r, "/api/resource", &events)
}

func errorBeforeResponse() MiddlewareResult {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(middleware.ErrorHandler())
	r.GET("/", func(c *gin.Context) {
		c.Error(&middleware.APIError{Code: "validation_failed", Message: "stable client message", Status: http.StatusBadRequest})
	})
	return perform("error-before-response", r, nil)
}

func errorAfterResponse() MiddlewareResult {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(middleware.ErrorHandler())
	r.GET("/", func(c *gin.Context) {
		c.JSON(http.StatusOK, gin.H{"status": "written"})
		c.Error(&middleware.APIError{Code: "internal_error", Message: "too late", Status: http.StatusInternalServerError})
	})
	return perform("error-after-response", r, nil)
}

func errorHandlerRegisteredTooLate() MiddlewareResult {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	r.Use(func(c *gin.Context) {
		c.Error(&middleware.APIError{Code: "validation_failed", Message: "never rendered", Status: http.StatusBadRequest})
		c.Abort()
	})
	r.Use(middleware.ErrorHandler())
	r.GET("/", func(c *gin.Context) {
		c.String(http.StatusOK, "unreachable")
	})
	return perform("error-handler-registered-too-late", r, nil)
}

func LoggerComparison() []LoggerComparisonResult {
	gin.SetMode(gin.TestMode)
	return []LoggerComparisonResult{
		{Setup: "gin.Default plus custom logger", LogLines: countLogLines(true)},
		{Setup: "gin.New plus custom logger", LogLines: countLogLines(false)},
	}
}

func countLogLines(withDefault bool) int {
	var buf bytes.Buffer
	oldWriter := gin.DefaultWriter
	gin.DefaultWriter = &buf
	defer func() { gin.DefaultWriter = oldWriter }()

	var r *gin.Engine
	if withDefault {
		r = gin.Default()
	} else {
		r = gin.New()
	}
	r.Use(func(c *gin.Context) {
		c.Next()
		fmt.Fprintln(&buf, "custom logger line")
	})
	r.GET("/", func(c *gin.Context) {
		c.String(http.StatusOK, "ok")
	})

	buf.Reset()
	w := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/", nil)
	r.ServeHTTP(w, req)
	return strings.Count(buf.String(), "\n")
}
