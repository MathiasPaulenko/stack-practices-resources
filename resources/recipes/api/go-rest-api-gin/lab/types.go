package lab

type MiddlewareResult struct {
	Name   string   `json:"name"`
	Status int      `json:"status"`
	Body   string   `json:"body"`
	Events []string `json:"events,omitempty"`
}

type LoggerComparisonResult struct {
	Setup    string `json:"setup"`
	LogLines int    `json:"logLines"`
}

type HTTPResult struct {
	Name          string `json:"name"`
	Method        string `json:"method"`
	Path          string `json:"path"`
	Authorization string `json:"authorization,omitempty"`
	RequestBody   string `json:"requestBody,omitempty"`
	Status        int    `json:"status"`
	Body          string `json:"body"`
	RequestID     string `json:"requestId"`
	Location      string `json:"location,omitempty"`
}

type ShutdownResult struct {
	Events       []string `json:"events"`
	ClientStatus int      `json:"clientStatus"`
	Error        string   `json:"error,omitempty"`
}

type Evidence struct {
	GoVersion        string                   `json:"goVersion"`
	GinVersion       string                   `json:"ginVersion"`
	Middleware       []MiddlewareResult       `json:"middleware"`
	LoggerComparison []LoggerComparisonResult `json:"loggerComparison"`
	HTTP             []HTTPResult             `json:"http"`
	Shutdown         ShutdownResult           `json:"shutdown"`
}
