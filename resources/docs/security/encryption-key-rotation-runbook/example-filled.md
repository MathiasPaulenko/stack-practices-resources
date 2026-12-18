# Filled Example — SQLite Envelope-Rewrap Drill

This is the runbook filled for the reproducible laboratory in this directory. It is
not a production war story. The value is that every count below is produced by
`rotation_lab.py` and can be regenerated with `generate_drill_output.py`.

## 0. Rotation Header

| Field | Value |
|-------|-------|
| Rotation name | `sqlite-envelope-rewrap-drill-20261218` |
| Runbook owner | Lab operator |
| Backup owner | Not needed — local disposable database |
| Comms channel | `drill-output.txt` |
| Execution window | Local rehearsal, no production window |
| Rollback deadline | Before forced retirement of `key_v1` |
| Old-key retirement deadline | After `count(key_v1)=0` and decrypt sample passes |
| Change/incident ticket | Local drill only |

## 1. Key Classification

| Field | Value |
|-------|-------|
| Key identity | `key_v1` → `key_v2` in a synthetic local keyring |
| Key purpose | wrap/unwrap per-record data encryption keys |
| Algorithm and type | AES-GCM, symmetric lab keys |
| Provider or store | application-managed keyring file |
| Rotation mechanism | rewrap |
| Data migration required? | rewrap-only; payload ciphertexts are not re-encrypted |
| Active encrypt/sign version | `key_v1` before rotation, `key_v2` after |
| Allowed decrypt/verify versions | `key_v1` and `key_v2` during overlap |
| Consumers | local SQLite verifier |
| Backup/restore dependency | none — disposable lab database |

## 3. Preflight Result

- [x] Mechanism identified as rewrap.
- [x] Database contains version metadata per row.
- [x] Migration commits each batch atomically.
- [x] Resume re-queries rows still marked `key_v1`.
- [x] Retirement is blocked while old ciphertexts remain.
- [x] Forced retirement exists only to demonstrate the failure mode.

## 4B. Execution Evidence

Initial state:

```text
initialized records=1000 active_version=key_v1
```

The first migration run was intentionally interrupted after 400 attempted row updates.
The batch boundary mattered: 250 rows were already committed, while 150 row updates in
the second batch rolled back.

```text
interrupted during batch; committed rows=250 rolled_back=150
```

Observed state before resume:

```text
key_v1 750
key_v2 250
```

Retirement was correctly refused at that point:

```text
BLOCKED key_v1 still protects 750 rows; retirement refused
```

Resume migrated only rows still encrypted under the old version:

```text
committed rows=750 batches=3 remaining_key_v1=0
```

Verification before retirement:

```text
PASS decrypted 5/5 sampled rows
```

Retirement after the gates passed:

```text
retired key_v1; remaining ciphertexts=0
```

## 6. Failure Demonstration

A second lab database was interrupted with 6 rows still protected by `key_v1` and 4
rows already migrated to `key_v2`. Forcing retirement made the failure measurable:

```text
retired key_v1; remaining ciphertexts=6
FAIL decrypted 4/6 sampled rows
```

The 4 passing rows were the rows already migrated to `key_v2`; the 2 rows sampled from
the unmigrated `key_v1` remainder could not be decrypted. That is the precise failure
the retirement gate exists to prevent.

## 7. Retirement Decision

| Gate | Evidence | Pass |
|------|----------|------|
| Count by key version | `remaining_key_v1=0` | [x] |
| Decrypt sample | `PASS decrypted 5/5 sampled rows` | [x] |
| New writes | Not applicable — static drill data | [x] |
| Consumer health | Local verifier passed | [x] |
| Backups/immutable data | Not applicable — disposable lab | [x] |
| Audit evidence | `drill-output.txt` regenerated from the real run | [x] |

Decision: retirement is safe in the first drill only after the resume and verification
steps. In the forced drill, retirement is the incident being demonstrated, not a model
to copy.
