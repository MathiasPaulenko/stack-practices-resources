package main

import (
	"log/slog"
	"os"

	"example.com/go-rest-api-gin/app"
	"example.com/go-rest-api-gin/server"
	"github.com/gin-gonic/gin"
)

func main() {
	gin.SetMode(gin.ReleaseMode)

	logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	token := os.Getenv("DEMO_BEARER_TOKEN")
	if token == "" {
		token = "demo-token"
		logger.Warn("DEMO_BEARER_TOKEN is not set; using the public demo token")
	}

	router := app.NewRouter(logger, token)
	if err := server.RunWithGracefulShutdown(router, ":8080"); err != nil {
		logger.Error("server stopped with error", "error", err)
		os.Exit(1)
	}
}
