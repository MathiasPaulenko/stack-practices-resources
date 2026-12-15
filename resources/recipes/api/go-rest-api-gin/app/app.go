package app

import (
	"log/slog"

	"example.com/go-rest-api-gin/handlers"
	"example.com/go-rest-api-gin/middleware"
	"github.com/gin-gonic/gin"
)

func NewRouter(logger *slog.Logger, demoToken string) *gin.Engine {
	r := gin.New()
	if err := r.SetTrustedProxies([]string{"127.0.0.1"}); err != nil {
		panic(err)
	}
	r.Use(
		middleware.RequestID(),
		middleware.Logger(logger),
		gin.Recovery(),
		middleware.ErrorHandler(),
	)

	r.GET("/health", handlers.Health)

	api := r.Group("/api/v1")
	api.Use(middleware.AuthRequired(demoToken))
	{
		api.GET("/users", handlers.ListUsers)
		api.POST("/users", handlers.CreateUser)
	}

	return r
}
