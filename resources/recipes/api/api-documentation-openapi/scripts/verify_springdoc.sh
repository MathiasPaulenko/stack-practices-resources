#!/usr/bin/env bash
set -euo pipefail
cd java
mvn -q package
java -jar target/openapi-docs-fixture-1.0.0.jar --server.port=8080 > ../results/logs/springdoc-server.log 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true' EXIT
for i in $(seq 1 45); do
  if curl -fsS http://127.0.0.1:8080/v3/api-docs -o ../results/springdoc-openapi.json 2>/dev/null; then
    break
  fi
  sleep 1
done
test -s ../results/springdoc-openapi.json
printf 'springdoc_openapi='
grep -Eo '"openapi"[[:space:]]*:[[:space:]]*"[^"]+"' ../results/springdoc-openapi.json | head -1
printf '%s\n' 'artifact=java/target/openapi-docs-fixture-1.0.0.jar'
