package handlers

import (
	"encoding/json"
	"errors"
	"io"
	"net/http"

	"example.com/go-rest-api-gin/middleware"
	"github.com/gin-gonic/gin"
)

type CreateUserRequest struct {
	Name  string `json:"name" binding:"required,min=2,max=50"`
	Email string `json:"email" binding:"required,email"`
	Age   int    `json:"age" binding:"gte=0,lte=150"`
}

type usersResponse struct {
	Users []string `json:"users"`
}

type userResponse struct {
	ID    int    `json:"id"`
	Name  string `json:"name"`
	Email string `json:"email"`
	Age   int    `json:"age"`
}

type healthResponse struct {
	Status string `json:"status"`
}

func ListUsers(c *gin.Context) {
	c.JSON(http.StatusOK, usersResponse{Users: []string{"alice", "bob"}})
}

func CreateUser(c *gin.Context) {
	var req CreateUserRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		bindingError(c, err)
		return
	}

	c.Header("Location", "/api/v1/users/1")
	c.JSON(http.StatusCreated, userResponse{ID: 1, Name: req.Name, Email: req.Email, Age: req.Age})
}

func Health(c *gin.Context) {
	c.JSON(http.StatusOK, healthResponse{Status: "ok"})
}

func bindingError(c *gin.Context, err error) {
	var syntaxErr *json.SyntaxError
	var typeErr *json.UnmarshalTypeError
	if errors.As(err, &syntaxErr) || errors.As(err, &typeErr) || errors.Is(err, io.EOF) || errors.Is(err, io.ErrUnexpectedEOF) {
		c.Error(&middleware.APIError{Code: "invalid_json", Message: "request body must be valid JSON", Status: http.StatusBadRequest})
		return
	}
	c.Error(&middleware.APIError{Code: "validation_failed", Message: "user payload does not match the schema", Status: http.StatusBadRequest})
}
