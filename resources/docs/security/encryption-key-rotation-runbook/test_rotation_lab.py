import pytest

from rotation_lab import (
    RetirementBlocked,
    RotationInterrupted,
    initialize_lab,
    jwks_overlap_seconds,
    key_counts,
    retire_key,
    rotate_keys,
    verify_sample,
)


def make_lab(tmp_path, records=10):
    db_path = tmp_path / "lab.db"
    keyring_path = tmp_path / "keyring.json"
    initialize_lab(db_path, keyring_path, records)
    return db_path, keyring_path


def test_interrupted_rotation_rolls_back_partial_batch_and_resumes(tmp_path):
    db_path, keyring_path = make_lab(tmp_path, records=10)

    with pytest.raises(RotationInterrupted) as excinfo:
        rotate_keys(
            db_path,
            keyring_path,
            old_version="key_v1",
            new_version="key_v2",
            batch_size=4,
            stop_after=6,
        )

    interrupted = excinfo.value
    assert interrupted.committed == 4
    assert interrupted.rolled_back == 2
    assert key_counts(db_path) == {"key_v1": 6, "key_v2": 4}

    result = rotate_keys(
        db_path,
        keyring_path,
        old_version="key_v1",
        new_version="key_v2",
        batch_size=4,
    )

    assert result.committed == 6
    assert key_counts(db_path) == {"key_v2": 10}


def test_retirement_is_blocked_while_old_ciphertexts_remain(tmp_path):
    db_path, keyring_path = make_lab(tmp_path, records=3)

    with pytest.raises(RetirementBlocked) as excinfo:
        retire_key(db_path, keyring_path, "key_v1")

    assert excinfo.value.remaining == 3
    assert verify_sample(db_path, keyring_path, sample_size=3).passed == 3


def test_forced_retirement_makes_remaining_rows_unreadable(tmp_path):
    db_path, keyring_path = make_lab(tmp_path, records=5)

    retire_key(db_path, keyring_path, "key_v1", force=True)
    verification = verify_sample(db_path, keyring_path, sample_size=5)

    assert verification.passed == 0
    assert verification.failed == 5


def test_verify_sample_uses_decrypt_only_key_during_overlap(tmp_path):
    db_path, keyring_path = make_lab(tmp_path, records=4)
    rotate_keys(
        db_path,
        keyring_path,
        old_version="key_v1",
        new_version="key_v2",
        batch_size=2,
    )

    verification = verify_sample(db_path, keyring_path, sample_size=4)

    assert verification.passed == 4
    assert verification.failed == 0


def test_jwks_overlap_adds_cache_token_lifetime_and_clock_skew():
    assert jwks_overlap_seconds(cache_ttl=300, token_lifetime=900, clock_skew=60) == 1260
