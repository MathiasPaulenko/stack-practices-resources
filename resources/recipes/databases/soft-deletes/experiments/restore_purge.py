"""Reproduce cascade restore and batched purge behavior for the soft-delete lab."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, UTC
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def compose(args: list[str], input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=ROOT,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )


def psql_script(script: str) -> subprocess.CompletedProcess[str]:
    return compose([
        "exec", "-T", "postgres", "psql",
        "-U", "demo", "-d", "soft_deletes_demo", "-v", "ON_ERROR_STOP=1",
    ], script)


def psql(sql: str) -> subprocess.CompletedProcess[str]:
    return compose([
        "exec", "-T", "postgres", "psql",
        "-U", "demo", "-d", "soft_deletes_demo",
        "-v", "ON_ERROR_STOP=1", "-tA", "-c", sql,
    ])


def scalar(sql: str) -> str:
    result = psql(sql)
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout.strip().splitlines()[-1]


def reset_postgres() -> None:
    result = psql_script((ROOT / "sql/schema_postgres.sql").read_text(encoding="utf-8"))
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)


def apply_restore_functions() -> None:
    result = psql_script((ROOT / "sql/restore_functions.sql").read_text(encoding="utf-8"))
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)


def first_error(result: subprocess.CompletedProcess[str]) -> str:
    text = (result.stderr or result.stdout).strip()
    return text.splitlines()[0] if text else ""


def restore_probe() -> dict:
    reset_postgres()
    apply_restore_functions()

    seed = """
    INSERT INTO users(id, email, name) VALUES
      (1, 'ana@example.com', 'Ana'),
      (2, 'carlos@example.com', 'Carlos');
    INSERT INTO posts(id, user_id, title) VALUES
      (1, 1, 'cascaded with Ana'),
      (2, 1, 'deleted before Ana'),
      (3, 2, 'Carlos post');
    UPDATE posts
       SET deleted_at = now(), deleted_by = 'admin', deletion_event_id = gen_random_uuid()
     WHERE id = 2;
    """
    seeded = psql_script(seed)
    if seeded.returncode != 0:
        raise RuntimeError(seeded.stderr or seeded.stdout)

    event_id = scalar("SELECT soft_delete_user_tree(1, 'ops-admin')")

    conflict_insert = psql("INSERT INTO users(id, email, name) VALUES (3, 'ana@example.com', 'Ana replacement')")
    if conflict_insert.returncode != 0:
        raise RuntimeError("the partial unique index should have allowed the replacement row: " + first_error(conflict_insert))

    conflict = psql(f"SELECT restore_user_tree(1, '{event_id}')")
    conflict_error = first_error(conflict)
    conflict_reproduced = conflict.returncode != 0 and "restore conflict" in conflict_error

    cleanup = psql("DELETE FROM users WHERE id = 3")
    if cleanup.returncode != 0:
        raise RuntimeError(cleanup.stderr or cleanup.stdout)

    restored_posts = int(scalar(f"SELECT restore_user_tree(1, '{event_id}')"))
    ana_active = int(scalar("SELECT count(*) FROM users WHERE id = 1 AND deleted_at IS NULL"))
    cascaded_post_active = int(scalar("SELECT count(*) FROM posts WHERE id = 1 AND deleted_at IS NULL"))
    independent_post_still_deleted = int(scalar("SELECT count(*) FROM posts WHERE id = 2 AND deleted_at IS NOT NULL"))

    output_lines = [
        f"restore_event={event_id}",
        f"restore_conflict_error={conflict_error}",
        f"posts_restored_with_parent={restored_posts}",
        f"ana_active={ana_active}",
        f"cascaded_post_active={cascaded_post_active}",
        f"independent_post_still_deleted={independent_post_still_deleted}",
    ]
    passed = (
        conflict_reproduced
        and restored_posts == 1
        and ana_active == 1
        and cascaded_post_active == 1
        and independent_post_still_deleted == 1
    )
    return {
        "passed": passed,
        "event_id": event_id,
        "conflict_error": conflict_error,
        "posts_restored_with_parent": restored_posts,
        "ana_active": ana_active,
        "cascaded_post_active": cascaded_post_active,
        "independent_post_still_deleted": independent_post_still_deleted,
        "output": "\n".join(output_lines),
    }


def purge_probe() -> dict:
    reset_postgres()
    fixture = """
    INSERT INTO users(id, email, name, deleted_at) VALUES
      (1, 'old@example.com', 'Old user', now() - interval '40 days'),
      (2, 'recent@example.com', 'Recent user', now() - interval '10 days'),
      (3, 'active@example.com', 'Active user', NULL),
      (4, 'old-no-posts@example.com', 'Old without posts', now() - interval '40 days');
    INSERT INTO posts(id, user_id, title, deleted_at) VALUES
      (1, 1, 'old post one', now() - interval '40 days'),
      (2, 1, 'old post two', now() - interval '40 days'),
      (3, 2, 'recent post', now() - interval '10 days'),
      (4, 3, 'active post', NULL),
      (5, 1, 'active child missed by cascade', NULL);
    """
    loaded = psql_script(fixture)
    if loaded.returncode != 0:
        raise RuntimeError(loaded.stderr or loaded.stdout)

    run = compose([
        "run", "--rm", "-T", "python-lab",
        "python", "purge_job.py", "--days", "30", "--batch-size", "1",
    ])
    output = run.stdout.strip()
    if run.returncode != 0:
        raise RuntimeError(output + "\n" + run.stderr)

    remaining_users = int(scalar("SELECT count(*) FROM users"))
    remaining_posts = int(scalar("SELECT count(*) FROM posts"))
    remaining_tombstones = int(scalar("SELECT (SELECT count(*) FROM users WHERE deleted_at IS NOT NULL) + (SELECT count(*) FROM posts WHERE deleted_at IS NOT NULL)"))

    output += f"\nremaining_users={remaining_users}\nremaining_posts={remaining_posts}\nremaining_tombstones={remaining_tombstones}"
    passed = (
        "posts batch 1: deleted 1" in output
        and "posts batch 2: deleted 1" in output
        and "posts batch 3: deleted 1" in output
        and "users batch 1: deleted 1" in output
        and "users batch 2: deleted 1" in output
        and remaining_users == 2
        and remaining_posts == 2
        and remaining_tombstones == 2
    )
    return {
        "passed": passed,
        "remaining_users": remaining_users,
        "remaining_posts": remaining_posts,
        "remaining_tombstones": remaining_tombstones,
        "output": output,
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    restore = restore_probe()
    purge = purge_probe()
    generated_at = datetime.now(UTC).isoformat(timespec="seconds")

    (RESULTS / "restore-output.txt").write_text(restore["output"] + "\n", encoding="utf-8")
    (RESULTS / "purge-output.txt").write_text(purge["output"] + "\n", encoding="utf-8")
    (RESULTS / "restore-purge.json").write_text(json.dumps({
        "generated_at": generated_at,
        "restore": restore,
        "purge": purge,
    }, indent=2), encoding="utf-8")

    print(restore["output"])
    print()
    print(purge["output"])
    if not restore["passed"] or not purge["passed"]:
        raise SystemExit("restore/purge probe failed")


if __name__ == "__main__":
    main()
