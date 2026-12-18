# Encryption Key Rotation Runbook — `<organization-or-system>`

## 0. Rotation Header

| Field | Value |
|-------|-------|
| Rotation name | `<key-or-system>-rotation-<yyyymmdd>` |
| Runbook owner | `<name>` — calls go/no-go |
| Backup owner | `<name>` — acts if the owner is unreachable |
| Comms channel | `<#channel-or-bridge>` |
| Execution window | `<start>` → `<end>` `<timezone>` |
| Rollback deadline | `<time>` — after this, fix forward |
| Old-key retirement deadline | `<date-time>` — not before verification passes |
| Change/incident ticket | `<link>` |

Post start, gate decisions, verification results, retirement, and close-out to the
channel. Attach outputs; do not write “checked” without evidence.

## 1. Classify the Key Before Touching Anything

A rotation plan is wrong if the mechanism is wrong. Fill this table first. If a row
does not match one mechanism, split the rotation.

| Field | Value |
|-------|-------|
| Key identity | `<ARN / key name / kid / fingerprint>` |
| Key purpose | `<encrypt / decrypt / sign / verify / wrap / unwrap>` |
| Algorithm and type | `<symmetric / asymmetric / HMAC / certificate-adjacent>` |
| Provider or store | `<AWS KMS / GCP KMS / Azure Key Vault / Vault / HSM / application>` |
| Rotation mechanism | `<managed-transparent / rewrap / re-encrypt / JWKS-overlap / coordinated-consumer>` |
| Data migration required? | `<no / rewrap-only / full re-encrypt / not applicable>` |
| Active encrypt/sign version | `<version>` |
| Allowed decrypt/verify versions | `<versions>` |
| Consumers | `<services, jobs, external integrators>` |
| Backup/restore dependency | `<backups or immutable objects that must remain readable>` |

### Mechanism selector

| If the key is... | Use... | Do not assume... |
|------------------|--------|------------------|
| Cloud KMS symmetric key with managed material rotation | Managed-transparent rotation | That you must rewrite existing ciphertexts |
| KEK wrapping application DEKs | Rewrap migration | That rotating the KEK magically rewrites stored DEKs |
| Application-level encryption key without envelope separation | Batch re-encryption | That decrypt/re-encrypt is the same as rewrap |
| JWT/JWKS signing key | Publish-then-sign overlap | That consumers reload JWKS immediately |
| HMAC or shared verification key | Coordinated consumer rollout | That both sides can switch at one exact second |
| TLS certificate/private key pair | Certificate renewal runbook | That certificate rotation is the same problem as KMS rotation |

## 2. Inventory and Blast Radius

| Key | Env | Mechanism | Consumer | Data/backups depending on it | Owner | Retirement gate |
|-----|-----|-----------|----------|------------------------------|-------|-----------------|
| `<id>` | `<prod>` | `<mechanism>` | `<service>` | `<tables/buckets/backups>` | `<team>` | `<objective gate>` |

Complete this before the window. Unknown consumers are a no-go, not a detail to
discover during rollback.

## 3. Preflight Gates

- [ ] The mechanism row in section 1 is complete and reviewed by the key owner.
- [ ] Current key/version identifiers are recorded exactly; aliases and direct references are distinguished.
- [ ] Consumers are deployed with support for the overlap state before the window.
- [ ] The rotation has been rehearsed against staging or a local drill at comparable data shape.
- [ ] Restore requirements are explicit: backups, archives, replicas, and immutable objects included.
- [ ] Rate limits and batch throughput are estimated; throttling is treated as a schedule risk.
- [ ] Rollback owner, rollback deadline, and point of no return are written down.
- [ ] Retirement of old material is blocked until the gates in section 7 pass.
- [ ] Audit logging is enabled for key use, admin actions, and failed decrypt/verify attempts.
- [ ] Emergency contacts for external consumers are confirmed if verification depends on them.

## 4. Rotation Procedure by Mechanism

Use only the subsection that matches section 1. Copy the others out of the execution copy.

### 4A. Managed-transparent cloud KMS rotation

Use when the provider rotates material under a stable key identity and keeps old
material available for decryption.

```bash
# AWS KMS example: symmetric customer-managed key with AWS-generated material
aws kms enable-key-rotation \
  --key-id <key-id-or-arn> \
  --rotation-period-in-days <days>

aws kms get-key-rotation-status --key-id <key-id-or-arn>
```

Execution checklist:

- [ ] Confirm the key is eligible for managed rotation. Do not apply this path to asymmetric, HMAC, imported-material, or custom-store keys unless the provider explicitly supports it.
- [ ] Record key ARN/key ID before and after rotation; they should remain stable.
- [ ] Verify applications still reference the stable key identity or alias.
- [ ] Run encrypt/decrypt or sign/verify smoke tests after the rotation event.
- [ ] Check CloudTrail/provider audit logs for the rotation event and failed decrypt calls.
- [ ] Do not run a data migration unless policy, crypto-erasure, or a format change independently requires it.

Rollback means stopping future automatic rotations where applicable and investigating
consumer failures. It does not mean reversing a completed transparent rotation or
restoring exported key material.

### 4B. Rewrap migration for envelope encryption

Use when DEKs are wrapped by a KEK and the ciphertext format records the KEK version.

- [ ] Create the new KEK version and keep the old version decrypt-capable.
- [ ] Count rows/objects by key version before starting.
- [ ] Run one small batch and verify decryptability before scaling.
- [ ] Migrate in batches that commit atomically. A crashed batch must either commit completely or roll back completely.
- [ ] Re-query the old-version set on resume; do not rely on a client-side checklist as the source of truth.
- [ ] Track throughput, throttling, and failures per batch.
- [ ] After migration, prove that no new writes use the old version.
- [ ] Keep the old key decrypt-capable until section 7 passes.

Batch evidence table:

| Batch | Rows/objects | Started | Finished | Failed | Retried | Evidence |
|-------|--------------|---------|----------|--------|---------|----------|
| `<n>` | `<count>` | `<time>` | `<time>` | `<count>` | `<count>` | `<log-link>` |

### 4C. Full re-encryption migration

Use only when rewrap is impossible: legacy ciphertexts lack key metadata, the data
format itself changes, or plaintext must move to a different cryptographic construction.

- [ ] Treat plaintext exposure as a risk: minimize memory lifetime, process isolation, and operator access.
- [ ] Make migration idempotent. A row/object already written under the new key must be skipped or safely overwritten with equivalent output.
- [ ] Write a version marker with every migrated ciphertext.
- [ ] Verify each batch by decrypting a sample with the new key and comparing checksums or application-level invariants.
- [ ] Plan for crashes: partial batches must not leave mixed state without a way to resume.
- [ ] Estimate KMS/API calls per item and compare with rate limits before choosing parallelism.
- [ ] Do not retire the old key until backups that must remain readable are migrated or deliberately excluded with approval.

### 4D. JWT/JWKS signing-key rotation

Use when verifiers consume public keys through JWKS or an equivalent key distribution mechanism.

Timeline:

1. Generate the new signing key and assign a unique `kid`.
2. Publish the new public key in JWKS while the old public key remains present.
3. Deploy/refresh verifiers so they can see both keys.
4. Switch signers to the new private key and `kid`.
5. Keep the old public key published for the calculated overlap window.
6. Remove the old public key only after the overlap window and verification pass.

Overlap calculation:

```text
publish-ahead window >= maximum real JWKS cache TTL
retirement window after the last old-key signature >= maximum token lifetime + allowed clock skew
conservative total budget = cache TTL + token lifetime + clock skew
```

Use the conservative total only when the procedure bounds the signer switch to the
publish-ahead window. Otherwise keep the old public key until you can establish the
last possible old-key signature.

| Field | Value |
|-------|-------|
| Old `kid` | `<kid>` |
| New `kid` | `<kid>` |
| New public key published at | `<time>` |
| Signer switched at | `<time>` |
| Maximum observed cache TTL | `<seconds>` |
| Maximum token lifetime | `<seconds>` |
| Clock skew allowance | `<seconds>` |
| Earliest safe removal time | `<time>` |

Verification:

- [ ] JWKS contains both keys during overlap and no duplicate `kid`.
- [ ] Tokens signed before the switch still verify with the old `kid`.
- [ ] Tokens signed after the switch verify with the new `kid`.
- [ ] Verifier logs show no spike in unknown-`kid` or signature-validation errors.
- [ ] External consumers have confirmed cache refresh or their documented TTL has elapsed.

### 4E. Coordinated shared verification key

Use for HMAC secrets, webhook signing keys, or keys copied to systems controlled by
another team or vendor.

- [ ] Prefer dual verification over synchronized cutover: receivers accept old and new for a bounded window.
- [ ] Rotate sender first only after receivers advertise dual verification.
- [ ] Record every external consumer and its confirmation channel.
- [ ] Keep a break-glass rollback sender configuration until the window closes.
- [ ] Do not count “message sent” as verification; count successful receiver validation.

## 5. Execution Log

| Time | Step | Owner | Result | Evidence |
|------|------|-------|--------|----------|
| `<time>` | `<step>` | `<name>` | `<pass/fail>` | `<link-or-output>` |

## 6. Rollback and Stop Conditions

Stop and reassess if any of these happen:

- decrypt/verify error rate rises above `<threshold>` for `<duration>`;
- unknown key/version errors appear in consumer logs;
- migration throughput makes completion before the rollback deadline impossible;
- a batch cannot be made atomic or resumable;
- external consumers cannot confirm overlap support.

Rollback by phase:

| Phase reached | Rollback action | Data/key state to preserve |
|---------------|-----------------|----------------------------|
| Before new key use | Stop; no consumer change needed | Existing key untouched |
| Overlap enabled, migration incomplete | Keep old key decrypt-capable; stop new writes if needed | Do not delete partially migrated data or versions |
| Migration complete, old key still active for decrypt | Keep old key; investigate before retrying retirement | Full rollback possible |
| Old key retired | No rollback to old key; restore from approved backup or fix forward | Point of no return |

In a compromise rotation, never “roll back” to the compromised key. Roll forward to
another clean key and expand revocation/invalidation instead.

## 7. Verification and Retirement Gates

Retire or disable old material only when every applicable row is green.

| Gate | Evidence required | Pass |
|------|-------------------|------|
| Count by key version | `count(old_version)=0` for live data, or documented exceptions | [ ] |
| Decrypt/verify sample | Sample from each data class passes with current keyring | [ ] |
| New writes | No new ciphertexts/tokens use old key for `<window>` | [ ] |
| Consumer health | No unknown-`kid`, decrypt, or signature-validation spike | [ ] |
| Backups/immutable data | Migrated, exempted with approval, or old key retained for restore | [ ] |
| External consumers | Confirmed or cache/TTL window elapsed | [ ] |
| Audit evidence | Outputs attached to ticket | [ ] |

Retirement record:

| Field | Value |
|-------|-------|
| Old version retired at | `<time>` |
| Retirement type | `<disable / schedule deletion / remove from JWKS / archive>` |
| Approved by | `<name>` |
| Exceptions approved | `<none or link>` |
| Next review date | `<date>` |

## 8. Emergency Rotation Differences

Use this section when the key is compromised or exposure is suspected. Do not wait
for the normal calendar.

- [ ] Treat the old key as hostile: stop new encrypt/sign use immediately.
- [ ] Revoke or invalidate dependent tokens/sessions where the key material could mint valid proofs.
- [ ] Rotate downstream secrets if the key protected them.
- [ ] Preserve forensic logs and key-use history before changing retention or deletion state.
- [ ] Keep decrypt-only access only as long as required for recovery; document every exception.
- [ ] Do not re-enable the compromised key for convenience.
