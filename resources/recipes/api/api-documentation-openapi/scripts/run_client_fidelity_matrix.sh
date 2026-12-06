#!/usr/bin/env bash
# Generates TypeScript, Python and Java clients from the 3.0 and 3.1 fixtures so
# compare_client_fidelity.py can measure what the "beta" 3.1 support actually ships.
# Runs inside the pinned Maven/JDK container, same as run_generator_matrix.sh.
set +e
JAR=/root/.m2/openapi-generator-cli-7.28.0.jar
if [ ! -f "$JAR" ]; then
  # the CLI artifact is a shaded executable jar, so a direct download is enough
  curl -fsSL -o "$JAR" --create-dirs https://repo1.maven.org/maven2/org/openapitools/openapi-generator-cli/7.28.0/openapi-generator-cli-7.28.0.jar
fi
mkdir -p results/fidelity results/logs
printf 'generator,spec,exit_code,log\n' > results/fidelity-matrix.csv
for spec in openapi-3.0 openapi-3.1; do
  for generator in typescript-axios python java; do
    out="results/fidelity/${generator}-${spec}"
    log="results/logs/fidelity-${generator}-${spec}.log"
    rm -rf "$out"
    java -jar "$JAR" generate -g "$generator" -i "fixtures/${spec}.yaml" -o "$out" >"$log" 2>&1
    code=$?
    printf '%s,%s,%s,%s\n' "$generator" "$spec" "$code" "$log" >> results/fidelity-matrix.csv
    echo "$generator $spec exit=$code"
  done
done
