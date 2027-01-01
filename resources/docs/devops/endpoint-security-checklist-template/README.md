# Endpoint Device Security Checklist Template — Companion

Runnable artifacts for the StackPractices
[endpoint security checklist](https://stackpractices.com/docs/endpoint-security-checklist-template/):
osquery compliance queries validated against pinned schemas, the validator that
catches the errors the old copies carried, the platform verification matrix
dataset, and the fleet-manager scripts.

The point of this repository: most endpoint checklists ship osquery queries
that fail the moment you run them. The legacy versions are preserved here as a
fixture (`queries/legacy-queries-2026.sql`) along with proof of how they fail,
and the corrected set ships with proof that it runs.

## Layout

```
checklist.md                      — the standalone copy-paste checklist
queries/
  endpoint-compliance.sql         — corrected queries, platform-tagged, schema-validated
  legacy-queries-2026.sql         — the broken originals, kept as a validator fixture
validate_queries.py               — schema validator (stdlib python, no dependencies)
build_platform_matrix.py          — generates the verification matrix from the specs
run_osquery_file.py               — executes a query file through osqueryi, transcripts
run-evidence.sh                   — regenerates every evidence file in one session
linux-lab/Dockerfile              — pinned ubuntu:24.04 + osquery 5.24.1 image
linux-lab/run-linux-lab.sh        — runs both query files on a real linux kernel
osquery-endpoint-matrix.json      — generated dataset: which controls verify where
specs/osquery-5.24.1/             — pinned osquery 5.24.1 table specifications
intune-compliance.ps1             — Intune/Graph compliance pull (parser-checked)
jamf-filevault-inventory.sh       — Jamf Pro API v4 FileVault inventory
ssh-passphrase-audit.sh           — finds SSH private keys without a passphrase
evidence/                         — real capture transcripts + methodology (see evidence/README.md)
```

## Quick start

```bash
# 1. Validate the corrected queries against the pinned osquery specs
python validate_queries.py queries/endpoint-compliance.sql
# PASS: all statements valid against pinned specs

# 2. Watch the validator catch the legacy copies (8 errors)
python validate_queries.py queries/legacy-queries-2026.sql --claim-platforms=windows,macos,linux

# 3. Run the queries on this host — download osquery 5.24.1 first
#    (https://github.com/osquery/osquery/releases/tag/5.24.1)
python run_osquery_file.py queries/endpoint-compliance.sql --osqueryi=/path/to/osqueryi

# 4. Regenerate all evidence transcripts in one session
bash run-evidence.sh /path/to/osqueryi

# 5. Run both query files on a real linux kernel (docker required)
bash linux-lab/run-linux-lab.sh

# 6. Re-record the terminal video — needs bash, python, osqueryi on PATH and vhs
vhs evidence/endpoint-verification.tape
```

## Verification status, honestly

| Artifact | Status |
| --- | --- |
| osquery queries | Executed on osqueryi 5.24.1 / Windows 11 (transcripts in `evidence/`); posix-tagged queries also executed on a real linux kernel via the pinned container (`linux-lab/`, transcript in `evidence/linux-container-run.txt`); the macOS-only table (`alf`) is schema-validated, not executed — no macOS host in the lab |
| ssh-passphrase-audit.sh | Executed against fixture keys — flags exactly the unprotected one |
| intune-compliance.ps1 | PowerShell parser clean; validated against the Graph v1.0 managedDevice reference; not run against a live tenant |
| jamf-filevault-inventory.sh | Validated against the Jamf Pro API v4 OpenAPI definition (excerpt pinned in `evidence/`); not run against a live server |

See `evidence/README.md` for the capture methodology and environment.
