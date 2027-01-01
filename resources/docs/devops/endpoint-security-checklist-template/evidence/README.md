# Evidence methodology

Everything in this directory comes from one capture session run by
`run-evidence.sh` at the companion root. Regenerate with:

```bash
bash run-evidence.sh /path/to/osqueryi   # osqueryi 5.24.1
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

## Environment of the canonical capture

- Host: Windows 11 Pro (build 26300), x86_64, **unprivileged** shell — which is
  exactly why the BitLocker query shows the WMI refusal. That is evidence, not
  a defect of the capture.
- osqueryi 5.24.1, official release zip from github.com/osquery/osquery.
- Captured 2027-01-01.

## What is NOT claimed

- macOS- and Linux-only queries (`mounts`/`disk_encryption`, `alf`,
  `usb_devices`) are schema-validated against the pinned 5.24.1 specs but were
  not executed here — no macOS or Linux host was available in the capture
  session. Their verification status is labeled as such wherever they appear.
- The Intune and Jamf scripts are validated against the current API references
  (Microsoft Graph v1.0 managedDevice, Jamf Pro API v4 OpenAPI) but were not
  run against live systems.
