#!/usr/bin/env bash
set +e
JAR=/root/.m2/repository/org/openapitools/openapi-generator-cli/7.28.0/openapi-generator-cli-7.28.0.jar
if [ ! -f "$JAR" ]; then
  mvn -q dependency:get -Dartifact=org.openapitools:openapi-generator-cli:7.28.0
fi
mkdir -p results/generated results/logs
printf 'tool,spec,generator,status,exit_code,log\n' > results/generator-matrix.csv
for spec in openapi-3.0 openapi-3.1 openapi-3.2; do
  for generator in typescript-axios python java; do
    out="results/generated/${generator}-${spec}"
    log="results/logs/${generator}-${spec}.log"
    rm -rf "$out"
    java -jar "$JAR" generate -g "$generator" -i "fixtures/${spec}.yaml" -o "$out" >"$log" 2>&1
    code=$?
    if [ "$code" -eq 0 ]; then status=pass; elif grep -qi 'not support\|unexpected\|SpecValidationException' "$log"; then status=fail; else status=fail; fi
    printf 'openapi-generator,%s,%s,%s,%s,%s\n' "$spec" "$generator" "$status" "$code" "$log" >> results/generator-matrix.csv
    echo "$spec $generator exit=$code"
  done
done
