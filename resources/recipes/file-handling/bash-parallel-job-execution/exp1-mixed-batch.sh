#!/usr/bin/env bash
# Experiment 1 — what actually lands in the joblog.
# A 10-job batch designed to produce every row type in one run:
#   ok-*  x4  -> exit 0 rows
#   slow-* x2 -> exit 0 rows with visibly longer Runtime
#   fail-* x2 -> exit 1 rows
#   hang-* x2 -> killed by --timeout 5, signal column tells them apart
set -uo pipefail
cd "$(dirname "$0")"

EXP=evidence/exp1-mixed-batch
rm -rf "$EXP"
mkdir -p "$EXP"

cat > "$EXP/jobs.txt" <<'EOF'
ok-01
ok-02
ok-03
ok-04
slow-01
slow-02
fail-01
fail-02
hang-01
hang-02
EOF

./run-batch.sh 4 "$EXP/jobs.txt" "$EXP/run" 5 > "$EXP/output.txt" 2>&1
echo "exp1 exit: $?"

cp "$EXP/run/joblog.txt" "$EXP/joblog.txt"
cp "$EXP/run/failed.txt" "$EXP/failed.txt" 2>/dev/null || true

echo "== exp1 done =="
cat "$EXP/output.txt"
