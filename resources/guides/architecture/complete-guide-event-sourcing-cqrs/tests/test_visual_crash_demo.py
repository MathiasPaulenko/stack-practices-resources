from lab.visual_crash_demo import oracle_failures


def outcome(mode: str, restart_applied: int, after_balance: int, after_count: int) -> dict:
    return {
        "mode": mode,
        "beforeRestart": (16500, 6),
        "restartApplied": restart_applied,
        "afterRestart": (after_balance, after_count),
        "checkpoint": 6,
    }


def test_oracle_accepts_the_expected_naive_and_idempotent_outcomes() -> None:
    naive = outcome("naive", 3, 24500, 9)
    idempotent = outcome("idempotent", 0, 16500, 6)

    assert oracle_failures(naive, idempotent) == []


def test_oracle_rejects_an_idempotent_reapply() -> None:
    naive = outcome("naive", 3, 24500, 9)
    idempotent = outcome("idempotent", 3, 24500, 9)

    failures = oracle_failures(naive, idempotent)

    assert any("idempotent restartApplied" in failure for failure in failures)
    assert any("idempotent afterRestart" in failure for failure in failures)
