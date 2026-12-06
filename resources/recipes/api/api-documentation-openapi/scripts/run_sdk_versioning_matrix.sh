#!/usr/bin/env bash
set +e
JAR=/root/.m2/repository/org/openapitools/openapi-generator-cli/7.28.0/openapi-generator-cli-7.28.0.jar
if [ ! -f "$JAR" ]; then
  mvn -q dependency:get -Dartifact=org.openapitools:openapi-generator-cli:7.28.0
fi
mkdir -p results/versioning results/logs
printf 'generator,fixture,exit_code,log\n' > results/versioning-matrix.csv
for fixture in book-api-v1 book-api-v2; do
  for generator in typescript-axios python java; do
    out="results/versioning/${generator}-${fixture}"
    log="results/logs/${generator}-${fixture}.log"
    rm -rf "$out"
    java -jar "$JAR" generate -g "$generator" -i "fixtures/${fixture}.yaml" -o "$out" >"$log" 2>&1
    code=$?
    printf '%s,%s,%s,%s\n' "$generator" "$fixture" "$code" "$log" >> results/versioning-matrix.csv
    echo "$fixture $generator exit=$code"
  done
done
