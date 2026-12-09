# Two-Factor Authentication (TOTP) Production Harness

Runnable companion for the StackPractices recipe. It measures how pyotp, otplib, and java-totp behave on RFC vectors and edge cases, then implements the part most examples skip: atomic single-use verification under concurrency.

## What is included

- `totp_service.py` — Python service backed by SQLite: encrypted secrets, pending enrollment, login challenges, replay-safe verification, rate limits, backup codes, and audit events.
- `totp-service.js` — Node.js service using otplib v13 and `node:sqlite` with the same conditional-update replay protection.
- `src/main/java/ReplayAwareTotp.java` — Java helper that returns the matched time step and persists it with a conditional JDBC update.
- `app.py` — small FastAPI adapter for the enrollment, confirmation, challenge, verification, and disable flow.
- `measure_harness.py`, `measure-otplib.js`, `TotpProbe.java` — cross-library measurement harness.
- `results/` — committed JSON and SVG artifacts from the measured run.

## Requirements

- Python 3.13+ with the packages in `requirements.txt`
- Node.js 22+ (`node:sqlite` is required; measured on Node.js 26)
- JDK 21 and Maven 3.9+ for the Java probe

## Run

```bash
python -m pip install -r requirements.txt
python -m pytest test_totp.py -q
npm install
npm test
python measure_harness.py
```

`measure_harness.py` writes fresh artifacts into `results/`. It runs the Java probe when `mvn` is available; without Maven it reuses the committed Java result when present and marks that reuse in the JSON.

Set `TOTP_ENCRYPTION_KEY` to 64 hex characters (32 random bytes) before using a persistent database. If it is omitted, the process generates a temporary key and secrets written by an earlier process cannot be decrypted after restart. Do not hardcode that key in the repository.

To try the HTTP adapter:

```bash
python -m uvicorn app:app --reload
```

The challenge-creation endpoint is demo wiring. In a real application, create the challenge inside the password-login handler after the first factor succeeds.

## Measured result

On 2026-12-09, with pyotp 2.11.2, otplib 13.6.0, and java-totp 1.7.1:

- all three raw verifiers accepted the same token repeatedly;
- 10 concurrent raw verifications accepted 10 times;
- the conditional SQL update accepted exactly 1 of 10 concurrent attempts and classified the other 9 as replay;
- pyotp accepted full-width Unicode digits, otplib rejected them with an input error, and java-totp returned false;
- java-totp accepted excess Base32 padding that pyotp and otplib rejected.

See `results/cross-library.json`, `results/replay-race.json`, and `results/otpauth-compat.json` for the exact output. The run also writes `results/api-flow.json` — a redacted end-to-end FastAPI flow with status codes and audit events — plus `results/enrollment-qr.png`, a scannable demo QR for the RFC-vector secret, `results/backup-code-keyspace.json` with the backup-code arithmetic, and the replay-race/keyspace SVG pairs generated from those artifacts. `results/api-docs-swagger.png` and `results/api-docs-swagger-mobile.png` are real browser captures of the running FastAPI adapter, with provenance in `results/api-docs-capture.json`.
