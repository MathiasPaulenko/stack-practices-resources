package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"sort"
	"strings"
	"time"
	"unicode/utf8"
)

const unreserved = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"

func uriEncode(text string) string {
	var out strings.Builder
	for _, b := range []byte(text) {
		if strings.ContainsRune(unreserved, rune(b)) {
			out.WriteByte(b)
		} else {
			fmt.Fprintf(&out, "%%%02X", b)
		}
	}
	return out.String()
}

func uriDecode(text string) (string, error) {
	bytes := make([]byte, 0, len(text))
	for i := 0; i < len(text); i++ {
		if text[i] == '%' {
			if i+2 >= len(text) {
				return "", fmt.Errorf("truncated percent escape")
			}
			value, err := hex.DecodeString(text[i+1 : i+3])
			if err != nil {
				return "", err
			}
			bytes = append(bytes, value[0])
			i += 2
		} else {
			bytes = append(bytes, text[i])
		}
	}
	if !utf8.Valid(bytes) {
		return "", fmt.Errorf("invalid UTF-8 in percent-decoded query")
	}
	return string(bytes), nil
}

type pair struct {
	key   string
	value string
}

func canonicalQueryE(query string) (string, error) {
	if query == "" {
		return "", nil
	}
	pairs := make([]pair, 0)
	for _, part := range strings.Split(query, "&") {
		keyPart, valuePart, found := strings.Cut(part, "=")
		if !found {
			valuePart = ""
		}
		key, err := uriDecode(keyPart)
		if err != nil {
			return "", err
		}
		value, err := uriDecode(valuePart)
		if err != nil {
			return "", err
		}
		pairs = append(pairs, pair{uriEncode(key), uriEncode(value)})
	}
	sort.Slice(pairs, func(i, j int) bool {
		if pairs[i].key == pairs[j].key {
			return pairs[i].value < pairs[j].value
		}
		return pairs[i].key < pairs[j].key
	})
	encoded := make([]string, 0, len(pairs))
	for _, item := range pairs {
		encoded = append(encoded, item.key+"="+item.value)
	}
	return strings.Join(encoded, "&"), nil
}

func canonicalQuery(query string) string {
	result, err := canonicalQueryE(query)
	if err != nil {
		panic(err)
	}
	return result
}

func canonicalStringE(method, path, query, timestamp string, body []byte) (string, error) {
	canonicalQuery, err := canonicalQueryE(query)
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(body)
	return strings.Join([]string{strings.ToUpper(method), path, canonicalQuery, timestamp, hex.EncodeToString(sum[:])}, "\n"), nil
}

func canonicalString(method, path, query, timestamp string, body []byte) string {
	result, err := canonicalStringE(method, path, query, timestamp, body)
	if err != nil {
		panic(err)
	}
	return result
}

func signE(secret, method, path, query, timestamp string, body []byte) (string, error) {
	canonical, err := canonicalStringE(method, path, query, timestamp, body)
	if err != nil {
		return "", err
	}
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(canonical))
	return hex.EncodeToString(mac.Sum(nil)), nil
}

func sign(secret, method, path, query, timestamp string, body []byte) string {
	result, err := signE(secret, method, path, query, timestamp, body)
	if err != nil {
		panic(err)
	}
	return result
}

func verify(secret, method, path, query, timestamp string, body []byte, signature string, now time.Time, maxAge time.Duration) bool {
	sentAt, err := time.Parse("2006-01-02T15:04:05Z", timestamp)
	if err != nil {
		return false
	}
	diff := now.Sub(sentAt)
	if diff < 0 {
		diff = -diff
	}
	if diff > maxAge {
		return false
	}
	expected, err := signE(secret, method, path, query, timestamp, body)
	if err != nil {
		return false
	}
	return subtle.ConstantTimeCompare([]byte(expected), []byte(strings.ToLower(signature))) == 1
}

func decode64(value string) []byte {
	decoded, err := base64.StdEncoding.DecodeString(value)
	if err != nil {
		panic(err)
	}
	return decoded
}

type result struct {
	ID               string `json:"id"`
	Canonical        string `json:"canonical"`
	CanonicalMatches bool   `json:"canonicalMatches"`
	Signature        string `json:"signature"`
	SignatureMatches bool   `json:"signatureMatches"`
	Verify           bool   `json:"verify"`
}

func conformance(file string) {
	data, err := os.ReadFile(file)
	if err != nil {
		panic(err)
	}
	results := make([]result, 0)
	for _, line := range strings.Split(strings.ReplaceAll(string(data), "\r\n", "\n"), "\n") {
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		fields := strings.Split(line, "\t")
		secret := string(decode64(fields[1]))
		method := fields[2]
		path := string(decode64(fields[3]))
		query := string(decode64(fields[4]))
		timestamp := fields[5]
		body := decode64(fields[6])
		canonical := string(decode64(fields[7]))
		signature := fields[8]
		gotCanonical := canonicalString(method, path, query, timestamp, body)
		gotSignature := sign(secret, method, path, query, timestamp, body)
		now, _ := time.Parse("2006-01-02T15:04:05Z", timestamp)
		results = append(results, result{
			ID: fields[0], Canonical: gotCanonical, CanonicalMatches: gotCanonical == canonical,
			Signature: gotSignature, SignatureMatches: gotSignature == signature,
			Verify: verify(secret, method, path, query, timestamp, body, signature, now, 5*time.Minute),
		})
	}
	encoded, _ := json.Marshal(results)
	fmt.Println(string(encoded))
}

type edgeResult struct {
	ID       string `json:"id"`
	Expected bool   `json:"expected"`
	Actual   bool   `json:"actual"`
	Threw    bool   `json:"threw"`
	Pass     bool   `json:"pass"`
}

func safeVerify(secret, method, path, query, timestamp string, body []byte, signature string, now time.Time, maxAge time.Duration) (actual bool, threw bool) {
	defer func() {
		if recover() != nil {
			actual = false
			threw = true
		}
	}()
	actual = verify(secret, method, path, query, timestamp, body, signature, now, maxAge)
	return
}

func edgeCases(file string) {
	data, err := os.ReadFile(file)
	if err != nil {
		panic(err)
	}
	results := make([]edgeResult, 0)
	for _, line := range strings.Split(strings.ReplaceAll(string(data), "\r\n", "\n"), "\n") {
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		fields := strings.Split(line, "\t")
		secret := string(decode64(fields[1]))
		method := fields[2]
		path := string(decode64(fields[3]))
		query := string(decode64(fields[4]))
		timestamp := fields[5]
		body := decode64(fields[7])
		signature := fields[8]
		expected := fields[9] == "true"
		actual := false
		threw := false
		now, err := time.Parse("2006-01-02T15:04:05Z", fields[6])
		if err != nil {
			threw = true
		} else {
			actual, threw = safeVerify(secret, method, path, query, timestamp, body, signature, now, 5*time.Minute)
		}
		pass := !threw && actual == expected
		results = append(results, edgeResult{
			ID: fields[0], Expected: expected, Actual: actual, Threw: threw, Pass: pass,
		})
	}
	encoded, _ := json.Marshal(results)
	fmt.Println(string(encoded))
}

func main() {
	if len(os.Args) == 3 && os.Args[1] == "--conformance" {
		conformance(os.Args[2])
		return
	}
	if len(os.Args) == 3 && os.Args[1] == "--edge-cases" {
		edgeCases(os.Args[2])
		return
	}
	body := []byte(`{"item":"book","qty":1}`)
	timestamp := "2025-01-02T03:04:05Z"
	signature := sign("test-secret", "POST", "/api/orders", "b=two%20words&a=1&a=2", timestamp, body)
	fmt.Println(signature)
	now, _ := time.Parse("2006-01-02T15:04:05Z", timestamp)
	fmt.Println(verify("test-secret", "POST", "/api/orders", "a=2&a=1&b=two%20words", timestamp, body, signature, now, 5*time.Minute))
}
