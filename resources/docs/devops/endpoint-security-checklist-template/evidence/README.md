# Evidence methodology

The transcripts come from one capture session run by `run-evidence.sh` at the
companion root; the linux transcript and the terminal video have their own
generators. Regenerate with:

```bash
bash run-evidence.sh /path/to/osqueryi   # windows transcripts — osqueryi 5.24.1
bash linux-lab/run-linux-lab.sh          # linux transcript — needs docker
vhs evidence/endpoint-verification.tape  # terminal video — needs vhs + osqueryi on PATH
```

## What each file is

| File | What it proves |
| --- | --- |
| `legacy-queries-on-windows.txt` | The four legacy osquery queries (the ones circulating in blogs and templates) fail on a real osqueryi 5.24.1 install — wrong tables for the platform, nonexistent columns. 4 statements, 4 errors. |
| `corrected-queries-on-windows.txt` | The corrected file runs: real rows for the cross-platform queries (Defender process, OS build), platform-tagged queries correctly skipped, and the BitLocker privilege trap captured live (zero rows + WMI error from an unprivileged scan). |
| `validator-report.txt` | `validate_queries.py` finds 8 schema errors in the legacy file when tested against the cross-platform claim it makes, and passes the corrected file clean. |
| `ssh-passphrase-audit-fixture.txt` | The SSH audit script flags exactly the fixture key without a passphrase and not the protected one. |
| `intune-powershell-parse.txt` | `intune-compliance.ps1` parses with zero errors. Syntax-level only — the script is not executed (no tenant available). |
| `jamf-v4-openapi-excerpt.json` | Pinned excerpt of the Jamf Pro API v4 OpenAPI definition for `GET /v4/computers-inventory`, fetched 2027-01-01 from developer.jamf.com — the source the Jamf script was validated against. Shows `diskEncryption.fileVault2Enabled` in the response schema. |
| `linux-container-run.txt` | Both query files executed inside the pinned ubuntu:24.04 + osquery 5.24.1 container (`linux-lab/`). The legacy encryption query returns zero rows with no error — the silent failure mode — while the other three error differently than on Windows; every posix-tagged corrected query runs clean and `os_version` returns real rows. |
| `endpoint-verification.tape` | The VHS tape that records the terminal video: validator failing the legacy file, passing the corrected one, and osqueryi executing both live. Every command in it executes for real. |
| `endpoint-verification.mp4` | 27-second terminal recording produced by the tape above — the same video embedded in the page. |

## Environment of the canonical capture

- Host: Windows 11 Pro (build 26300), x86_64, **unprivileged** shell — which is
  exactly why the BitLocker query shows the WMI refusal. That is evidence, not
  a defect of the capture.
- osqueryi 5.24.1, official release zip from github.com/osquery/osquery.
- Captured 2027-01-01.

## What is NOT claimed

- The macOS-only table (`alf`) is schema-validated against the pinned 5.24.1
  specs but not executed anywhere in this lab — there is no macOS host
  available. posix-tagged queries do execute on a real linux kernel inside the
  pinned container; rows there describe the container's view (its PID
  namespace and the docker VM's `/sys`), not a bare-metal fleet device.
- The Intune and Jamf scripts are validated against the current API references
  (Microsoft Graph v1.0 managedDevice, Jamf Pro API v4 OpenAPI) but were not
  run against live systems.
