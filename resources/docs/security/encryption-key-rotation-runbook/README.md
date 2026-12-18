# Encryption Key Rotation Runbook — Companion Resources

Companion files for the [Encryption Key Rotation Runbook](https://stackpractices.com/docs/encryption-key-rotation-runbook/) on StackPractices.com.

The main artifact is a reproducible local drill. It models envelope encryption with per-record DEKs wrapped by versioned KEKs, interrupts a migration mid-batch, resumes it, blocks unsafe retirement, and shows what happens if someone force-retires the old key too early.

## What's included

| File | Description |
|------|-------------|
| `migration-runbook.md` | Blank English runbook template embedded in the article |
| `migration-runbook.es.md` | Blank Spanish runbook template embedded in the Spanish article |
| `example-filled.md` | English filled example using the real drill output |
| `example-filled.es.md` | Spanish filled example using the same drill output |
| `rotation_lab.py` | Executable SQLite/envelope-encryption drill and JWKS overlap calculator |
| `test_rotation_lab.py` | Pytest suite covering interruption, resume, verification, and retirement failure |
| `generate_drill_output.py` | Regenerates `drill-output.txt` from a real run |
| `generate_jwks_timeline.py` | Regenerates the JWKS overlap timeline SVGs (desktop/mobile, EN/ES) embedded in the article |
| `drill-output.txt` | Stable captured output of the full drill |
| `verify_rotation.sh` | Convenience verifier for a local drill database |
| `migrate_keys.py` | Compatibility wrapper for batch rewrap migrations |
| `rotation-mechanisms.json` | Provider/mechanism matrix with verification date and primary sources |
| `jwks-dual-key.json` | Structurally valid synthetic JWKS with two RSA public keys |
| `results/jwks-overlap-timeline*.svg` | Generated timeline figure embedded in the article (4 variants) |
| `dual-key-config.yaml` | Drill parameters documented in YAML |
| `requirements.txt` | Python dependencies |

## Quick start

```bash
pip install -r requirements.txt
python -m pytest test_rotation_lab.py -q
python generate_drill_output.py
cat drill-output.txt
```

Run a small drill manually:

```bash
python rotation_lab.py init --db drill.db --keyring drill-keyring.json --records 100
python rotation_lab.py rotate --db drill.db --keyring drill-keyring.json --batch-size 25
python rotation_lab.py verify --db drill.db --keyring drill-keyring.json --sample 5
./verify_rotation.sh drill.db drill-keyring.json 5
```

Calculate a JWKS overlap window:

```bash
python rotation_lab.py jwks-overlap --cache-ttl 300 --token-lifetime 900 --clock-skew 60
```

## Safety boundary

This is a laboratory, not a key manager. Keys are synthetic, the keyring exists only to make the failure modes reproducible, and `--force` on retirement is intentionally unsafe. Do not copy the keyring design into production.

## References

- [AWS KMS key rotation](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html)
- [Google Cloud KMS key rotation](https://docs.cloud.google.com/kms/docs/rotate-key)
- [Azure Key Vault key rotation](https://learn.microsoft.com/en-us/azure/key-vault/keys/how-to-configure-key-rotation)
- [HashiCorp Vault Transit API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
