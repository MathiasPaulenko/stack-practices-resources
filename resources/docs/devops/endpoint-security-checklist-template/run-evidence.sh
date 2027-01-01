#!/bin/bash
# Regenerate every evidence transcript in evidence/ in a single capture session.
#
# Requirements:
#   - osqueryi 5.24.1 — pass the binary path as $1 or set OSQUERYI
#   - python 3 on PATH
#   - ssh-keygen on PATH (for the passphrase-audit fixture)
#   - powershell on PATH (for the Intune script parse check; Windows only)
#
# The transcripts capture one real machine at one point in time. Regenerating
# them on a different host or OS produces different rows — that is the point of
# host-scoped compliance queries. What must always hold: the legacy file errors
# out, the corrected file validates clean, and the ssh fixture flags exactly the
# key without a passphrase.
set -uo pipefail
cd "$(dirname "$0")"

OSQUERYI_BIN="${1:-${OSQUERYI:-osqueryi}}"

echo "== 1/4 legacy queries through real osqueryi =="
python run_osquery_file.py queries/legacy-queries-2026.sql --osqueryi="$OSQUERYI_BIN" \
  > evidence/legacy-queries-on-windows.txt 2>&1
cat evidence/legacy-queries-on-windows.txt

echo "== 2/4 corrected queries through real osqueryi =="
python run_osquery_file.py queries/endpoint-compliance.sql --osqueryi="$OSQUERYI_BIN" \
  > evidence/corrected-queries-on-windows.txt 2>&1
cat evidence/corrected-queries-on-windows.txt

echo "== 3/4 schema validator on both files =="
{
  echo "# validator report"
  echo "# legacy file validated with the cross-platform claim it makes in prose:"
  echo
  python validate_queries.py queries/legacy-queries-2026.sql --claim-platforms=windows,macos,linux
  legacy_ec=$?
  echo
  echo "exit code: $legacy_ec"
  echo
  echo "# corrected file:"
  echo
  python validate_queries.py queries/endpoint-compliance.sql
  corrected_ec=$?
  echo
  echo "exit code: $corrected_ec"
} > evidence/validator-report.txt 2>&1
cat evidence/validator-report.txt

echo "== 4/4 ssh passphrase audit against fixture keys =="
FIXTURE_HOME=".fixture-home"
rm -rf "$FIXTURE_HOME"
mkdir -p "$FIXTURE_HOME/.ssh"
ssh-keygen -q -t ed25519 -f "$FIXTURE_HOME/.ssh/id_no_passphrase" -N "" -C "fixture-no-passphrase"
ssh-keygen -q -t ed25519 -f "$FIXTURE_HOME/.ssh/id_with_passphrase" -N "fixture-pass" -C "fixture-with-passphrase"
{
  echo "# ssh-passphrase-audit.sh run against a fixture HOME with two keys:"
  echo "#   id_no_passphrase   — no passphrase (must be flagged)"
  echo "#   id_with_passphrase — has a passphrase (must NOT be flagged)"
  echo
  HOME="$FIXTURE_HOME" bash ssh-passphrase-audit.sh
} > evidence/ssh-passphrase-audit-fixture.txt 2>&1
rm -rf "$FIXTURE_HOME"
cat evidence/ssh-passphrase-audit-fixture.txt

if command -v powershell >/dev/null 2>&1; then
  echo "== bonus: Intune PowerShell parse check =="
  {
    echo "# PowerShell parser check of intune-compliance.ps1"
    echo "# (abstract syntax parse only — the script is not executed)"
    echo
    powershell -NoProfile -Command "
      \$errors = \$null; \$tokens = \$null
      [System.Management.Automation.Language.Parser]::ParseFile('intune-compliance.ps1', [ref]\$tokens, [ref]\$errors) | Out-Null
      if (\$errors.Count -eq 0) { 'PASS: 0 parse errors' } else { \$errors | ForEach-Object { \$_.Message } }
    "
  } > evidence/intune-powershell-parse.txt 2>&1
  cat evidence/intune-powershell-parse.txt
fi

echo
echo "evidence regenerated in evidence/"
