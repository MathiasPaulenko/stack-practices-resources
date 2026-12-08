package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"gopkg.in/yaml.v3"
)

type DatabaseConfig struct {
	Host     string `yaml:"host" json:"host"`
	Port     int    `yaml:"port" json:"port"`
	Username string `yaml:"username" json:"username"`
	Password string `yaml:"password" json:"password"`
}

type AppConfig struct {
	AppName        string         `yaml:"appName" json:"appName"`
	Version        string         `yaml:"version" json:"version"`
	Country        string         `yaml:"country" json:"country"`
	Environment    string         `yaml:"environment" json:"environment"`
	Debug          bool           `yaml:"debug" json:"debug"`
	AllowedOrigins []string       `yaml:"allowedOrigins" json:"allowedOrigins"`
	Database       DatabaseConfig `yaml:"database" json:"database"`
}

type validationError struct {
	Path    string `json:"path"`
	Type    string `json:"type"`
	Message string `json:"message"`
}

type resultPayload struct {
	Validator string            `json:"validator"`
	Fixture   string            `json:"fixture"`
	Status    string            `json:"status"`
	Errors    []validationError `json:"errors"`
}

func emit(payload resultPayload) {
	raw, _ := json.Marshal(payload)
	fmt.Printf("RESULT_JSON=%s\n", raw)
}

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: validate_config <fixture>")
		os.Exit(64)
	}
	fixture := os.Args[1]
	name := filepath.Base(fixture)
	content, readErr := os.ReadFile(fixture)
	if readErr != nil {
		fmt.Println("PARSE_ERROR " + readErr.Error())
		os.Exit(2)
	}

	var config AppConfig
	var err error
	if strings.HasSuffix(name, ".json") {
		decoder := json.NewDecoder(bytes.NewReader(content))
		decoder.DisallowUnknownFields()
		err = decoder.Decode(&config)
	} else {
		decoder := yaml.NewDecoder(bytes.NewReader(content))
		decoder.KnownFields(true)
		err = decoder.Decode(&config)
	}
	if err != nil {
		fmt.Printf("PARSE_ERROR %T: %v\n", err, err)
		emit(resultPayload{Validator: "go-yaml-v3-strict", Fixture: name, Status: "parse-error", Errors: []validationError{{Path: "", Type: fmt.Sprintf("%T", err), Message: err.Error()}}})
		os.Exit(2)
	}

	errors := make([]validationError, 0)
	add := func(path, message string) {
		errors = append(errors, validationError{Path: path, Type: "constraint", Message: message})
	}
	if config.AppName == "" { add("appName", "must not be empty") }
	if config.Version == "" { add("version", "must not be empty") }
	if len(config.Country) != 2 { add("country", "must be exactly 2 characters") }
	if config.Environment == "" { config.Environment = "dev" }
	if config.Environment != "dev" && config.Environment != "staging" && config.Environment != "prod" { add("environment", "must be one of dev, staging, prod") }
	if config.Database.Host == "" { add("database.host", "must not be empty") }
	if config.Database.Port < 1 || config.Database.Port > 65535 { add("database.port", "must be between 1 and 65535") }
	if config.Database.Username == "" { add("database.username", "must not be empty") }
	if len(config.Database.Password) < 8 { add("database.password", "must be at least 8 characters") }

	if len(errors) == 0 {
		fmt.Printf("STATUS=valid appName=%s port=%d\n", config.AppName, config.Database.Port)
		emit(resultPayload{Validator: "go-yaml-v3-strict", Fixture: name, Status: "valid", Errors: errors})
		return
	}
	for _, item := range errors {
		fmt.Printf("ERROR path=%s msg=%s\n", item.Path, item.Message)
	}
	fmt.Printf("STATUS=invalid errors=%d\n", len(errors))
	emit(resultPayload{Validator: "go-yaml-v3-strict", Fixture: name, Status: "invalid", Errors: errors})
	os.Exit(1)
}
