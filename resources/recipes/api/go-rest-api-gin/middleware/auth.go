package middleware

import (
	"crypto/subtle"
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
)

func AuthRequired(expectedToken string) gin.HandlerFunc {
	if expectedToken == "" {
		panic("AuthRequired expects a non-empty demo token")
	}

	return func(c *gin.Context) {
		header := c.GetHeader("Authorization")
		if header == "" {
			AbortWithError(c, http.StatusUnauthorized, "missing_token", "Authorization Bearer token required")
			return
		}

		scheme, token, found := strings.Cut(header, " ")
		if !found || !strings.EqualFold(scheme, "Bearer") || token == "" || strings.Contains(token, " ") {
			AbortWithError(c, http.StatusUnauthorized, "invalid_token_format", "Authorization must use the Bearer scheme")
			return
		}

		if subtle.ConstantTimeCompare([]byte(token), []byte(expectedToken)) != 1 {
			AbortWithError(c, http.StatusUnauthorized, "invalid_token", "token is not valid")
			return
		}

		c.Set("subject", "demo-user")
		c.Next()
	}
}
