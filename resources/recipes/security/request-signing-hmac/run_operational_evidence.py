"""Run deterministic replay-ordering and key-rotation evidence scenarios."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

from hmac_core import sign, verify

ROOT = Path(__file__).parent
OUTPUT = ROOT / "results" / "replay-rotation.json"
SECRET = "correct-horse-test-key"
TIMESTAMP = "2025-01-02T03:04:06Z"
NOW = datetime(2025, 1, 2, 3, 4, 6, tzinfo=timezone.utc)
BODY = b'{"item":"book","qty":1}'
METHOD = "POST"
PATH = "/api/orders"
QUERY = "b=two%20words&a=1&a=2"


def load_module(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def replay_evidence() -> list[dict]:
    nonce_module = load_module("nonce_cache", "nonce-cache.py")
    cache = nonce_module.NonceCache()

    def process(replay_key: str, signature: str) -> dict:
        verified = verify(SECRET, METHOD, PATH, QUERY, TIMESTAMP, BODY, signature, now=NOW)
        inserted = False
        if verified:
            inserted = cache.check_and_add(replay_key)
        accepted = verified and inserted
        return {
            "signatureVerified": verified,
            "replayStateInserted": inserted,
            "accepted": accepted,
        }

    valid_signature = sign(SECRET, METHOD, PATH, QUERY, TIMESTAMP, BODY)
    first_key = "sig:" + valid_signature[:16]
    second_key = "sig:fresh-request"
    rows = []
    rows.append({"id": "valid-first", **process(first_key, valid_signature)})
    rows.append({"id": "exact-replay", **process(first_key, valid_signature)})
    rows.append({"id": "bad-signature-fresh-key", **process(second_key, "0" * 64)})
    rows.append({"id": "valid-after-bad-signature", **process(second_key, valid_signature)})
    return rows


def rotation_evidence() -> list[dict]:
    rotation_module = load_module("key_rotation", "key-rotation.py")
    rotator_module = load_module("key_rotator", "key-rotator.py")
    rows = []

    overlap = rotation_module.KeyRotation(current_key="secret-v1", overlap_seconds=3600)
    body_text = BODY.decode("utf-8")
    canonical_args = (METHOD, PATH, TIMESTAMP, body_text)
    import hashlib
    import hmac

    def overlap_sign(secret: str) -> str:
        from hmac_core import canonical_string
        canonical = canonical_string(METHOD, PATH, "", TIMESTAMP, BODY).encode("utf-8")
        return hmac.new(secret.encode(), canonical, hashlib.sha256).hexdigest()

    sig_v1 = overlap_sign("secret-v1")
    sig_v2 = overlap_sign("secret-v2")
    rows.append({
        "id": "overlap-before-rotation-v1",
        "validKeys": overlap.get_valid_keys(),
        "v1Accepted": overlap.verify(sig_v1, *canonical_args),
        "v2Accepted": overlap.verify(sig_v2, *canonical_args),
    })
    overlap.rotate("secret-v2")
    rows.append({
        "id": "overlap-during-window",
        "validKeys": overlap.get_valid_keys(),
        "v1Accepted": overlap.verify(sig_v1, *canonical_args),
        "v2Accepted": overlap.verify(sig_v2, *canonical_args),
    })
    overlap.rotation_time -= 3601
    rows.append({
        "id": "overlap-after-window",
        "validKeys": overlap.get_valid_keys(),
        "v1Accepted": overlap.verify(sig_v1, *canonical_args),
        "v2Accepted": overlap.verify(sig_v2, *canonical_args),
    })

    versioned = rotator_module.KeyRotator()
    versioned.add_key("v1", "secret-v1")
    tagged_v1 = versioned.sign(METHOD, PATH, body_text, TIMESTAMP)
    versioned.add_key("v2", "secret-v2")
    tagged_v2 = versioned.sign(METHOD, PATH, body_text, TIMESTAMP)
    rows.append({
        "id": "versioned-during-rollout",
        "v1Accepted": versioned.verify(METHOD, PATH, body_text, TIMESTAMP, tagged_v1),
        "v2Accepted": versioned.verify(METHOD, PATH, body_text, TIMESTAMP, tagged_v2),
    })
    versioned.retire_key("v1")
    rows.append({
        "id": "versioned-after-v1-retired",
        "v1Accepted": versioned.verify(METHOD, PATH, body_text, TIMESTAMP, tagged_v1),
        "v2Accepted": versioned.verify(METHOD, PATH, body_text, TIMESTAMP, tagged_v2),
    })
    return rows


def main() -> None:
    replay = replay_evidence()
    rotation = rotation_evidence()
    expected_replay = [True, False, False, True]
    actual_replay = [row["accepted"] for row in replay]
    rotation_pass = (
        rotation[0]["v1Accepted"] is True
        and rotation[1]["v1Accepted"] is True
        and rotation[1]["v2Accepted"] is True
        and rotation[2]["v1Accepted"] is False
        and rotation[2]["v2Accepted"] is True
        and rotation[3]["v1Accepted"] is True
        and rotation[3]["v2Accepted"] is True
        and rotation[4]["v1Accepted"] is False
        and rotation[4]["v2Accepted"] is True
    )
    payload = {
        "methodology": {
            "note": "Deterministic logical-clock scenarios; rotation expiry is simulated by moving rotation_time beyond the overlap window.",
            "timestamp": TIMESTAMP,
        },
        "replay": replay,
        "rotation": rotation,
        "summary": {
            "replayExpected": expected_replay,
            "replayActual": actual_replay,
            "replayPass": actual_replay == expected_replay,
            "rotationPass": rotation_pass,
            "pass": actual_replay == expected_replay and rotation_pass,
        },
    }
    OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"replay {actual_replay}; rotation pass: {rotation_pass}")
    if not payload["summary"]["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
