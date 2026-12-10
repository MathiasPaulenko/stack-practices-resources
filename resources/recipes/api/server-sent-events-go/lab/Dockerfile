FROM golang:1.25-alpine
# gcc+musl-dev are needed for `go test -race` (the race detector requires cgo)
RUN apk add --no-cache gcc musl-dev busybox-extras
WORKDIR /src
COPY go.mod ./
COPY sse ./sse
COPY cmd ./cmd
RUN go build -o /bin/sse-server ./cmd/server \
 && go build -o /bin/sse-measure ./cmd/measure \
 && go build -o /bin/sse-churn ./cmd/churn \
 && go build -o /bin/sse-slowclient ./cmd/slowclient \
 && go build -o /bin/sse-conncost ./cmd/conncost
# curl is what the replay/wire captures (and readers poking at the lab) use
RUN apk add --no-cache curl
