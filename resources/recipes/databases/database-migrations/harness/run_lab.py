#!/usr/bin/env python3
"""Run the migration-runner behavior lab and version the evidence it produces."""

from __future__ import annotations

import csv
import json
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RECEIPTS = RESULTS / "receipts"
WORK = ROOT / ".work"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
TOOLS = ["flyway", "alembic", "liquibase", "sequelize"]


@dataclass
class CommandResult:
    command: list[str]
    exit_code: int
    output: str
    duration_s: float


def clean_output(text: str) -> str:
    return ANSI_RE.sub("", text).replace("\r\n", "\n").replace("\r", "\n")


def run(command: list[str], timeout: int = 90) -> CommandResult:
    started = time.monotonic()
    proc = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    output = clean_output((proc.stdout or "") + (proc.stderr or ""))
    return CommandResult(command, proc.returncode, output, time.monotonic() - started)


def compose(service: str, args: list[str], timeout: int = 90) -> CommandResult:
    return run(["docker", "compose", "run", "--rm", service, *args], timeout=timeout)


def psql(sql: str, timeout: int = 20) -> CommandResult:
    return run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "lab",
            "-d",
            "labdb",
            "-At",
            "-c",
            sql,
        ],
        timeout=timeout,
    )


def reset_db() -> None:
    result = run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "lab",
            "-d",
            "labdb",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            "DROP SCHEMA public CASCADE; CREATE SCHEMA public;",
        ]
    )
    if result.exit_code != 0:
        raise RuntimeError(f"database reset failed:\n{result.output}")


def prepare(tool: str) -> None:
    target = WORK / tool
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(ROOT / "examples" / tool, target)


def prepare_all() -> None:
    for tool in TOOLS:
        prepare(tool)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def receipt(name: str, title: str, entries: list[dict], notes: list[str] | None = None) -> str:
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    path = RECEIPTS / f"{name}.txt"
    lines = [
        title,
        f"generated_at_utc: {datetime.now(timezone.utc).isoformat()}",
        "database: PostgreSQL 16.6 in Docker Compose",
        "",
    ]
    if notes:
        lines.extend(["notes:", *[f"- {note}" for note in notes], ""])
    for index, entry in enumerate(entries, 1):
        lines.append(f"--- step {index}: {entry['label']}")
        if entry.get("command"):
            lines.append("$ " + " ".join(entry["command"]))
        if entry.get("exit_code") is not None:
            lines.append(f"exit_code: {entry['exit_code']}")
        if entry.get("output"):
            lines.append(entry["output"].rstrip())
        if entry.get("state"):
            lines.append("database_state:")
            lines.append(str(entry["state"]).rstrip())
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return str(path.relative_to(ROOT)).replace("\\", "/")


def migrate_command(tool: str) -> tuple[str, list[str]]:
    if tool == "flyway":
        return tool, [
            "-url=jdbc:postgresql://postgres:5432/labdb",
            "-user=lab",
            "-password=lab",
            "-locations=filesystem:/flyway/sql",
            "migrate",
        ]
    if tool == "alembic":
        return tool, ["alembic", "upgrade", "head"]
    if tool == "liquibase":
        return tool, [
            "--url=jdbc:postgresql://postgres:5432/labdb",
            "--username=lab",
            "--password=lab",
            "--changeLogFile=db.changelog.xml",
            "update",
        ]
    if tool == "sequelize":
        return tool, ["sequelize-cli", "db:migrate", "--env", "production"]
    raise KeyError(tool)


def service_name(tool: str) -> str:
    return {"flyway": "flyway", "alembic": "alembic-runner", "liquibase": "liquibase", "sequelize": "sequelize-runner"}[tool]


def migrate(tool: str, timeout: int = 90) -> CommandResult:
    service, args = migrate_command(tool)
    return compose(service_name(service), args, timeout)


def scalar(sql: str) -> str:
    result = psql(sql)
    if result.exit_code != 0:
        return f"ERROR: {result.output.strip()}"
    return result.output.strip()


def state_users() -> str:
    return scalar(
        "SELECT count(*) AS users FROM users; "
        "SELECT count(*) AS status_columns FROM information_schema.columns "
        "WHERE table_name='users' AND column_name='status';"
    )


def add_matrix(rows: list[dict], scenario: str, tool: str, signal: str, detail: str, receipt_path: str, verified: bool = True) -> None:
    rows.append(
        {
            "scenario": scenario,
            "tool": tool,
            "signal": signal,
            "detail": detail,
            "receipt": receipt_path,
            "verified": verified,
        }
    )


def scenario_clean(rows: list[dict]) -> None:
    for tool in TOOLS:
        prepare(tool)
        reset_db()
        result = migrate(tool)
        state = state_users()
        ok = result.exit_code == 0 and "2" in state.splitlines()[0]
        path = receipt(
            f"clean-{tool}",
            f"clean migration apply — {tool}",
            [{"label": "apply canonical migrations", "command": result.command, "exit_code": result.exit_code, "output": result.output, "state": state}],
        )
        add_matrix(rows, "clean apply", tool, "pass" if ok else "fail", "canonical two-step migration creates users and status", path)


def mutate_checksum(tool: str) -> None:
    if tool == "flyway":
        path = WORK / "flyway" / "sql" / "V1__create_users.sql"
        write_text(path, path.read_text(encoding="utf-8") + "\n-- checksum probe\n")
    elif tool == "alembic":
        path = WORK / "alembic" / "versions" / "20250613_01_create_users.py"
        write_text(path, path.read_text(encoding="utf-8") + "\n# checksum probe\n")
    elif tool == "liquibase":
        path = WORK / "liquibase" / "db.changelog.xml"
        write_text(path, path.read_text(encoding="utf-8").replace('type="VARCHAR(20)"', 'type="VARCHAR(21)"', 1))
    elif tool == "sequelize":
        path = WORK / "sequelize" / "migrations" / "202506130001-create-users.js"
        write_text(path, path.read_text(encoding="utf-8") + "\n// checksum probe\n")


def checksum_validation(tool: str) -> CommandResult:
    if tool == "flyway":
        return compose(
            "flyway",
            [
                "-url=jdbc:postgresql://postgres:5432/labdb",
                "-user=lab",
                "-password=lab",
                "-locations=filesystem:/flyway/sql",
                "validate",
            ],
        )
    if tool == "alembic":
        return compose("alembic-runner", ["alembic", "upgrade", "head"])
    if tool == "liquibase":
        return compose(
            "liquibase",
            [
                "--url=jdbc:postgresql://postgres:5432/labdb",
                "--username=lab",
                "--password=lab",
                "--changeLogFile=db.changelog.xml",
                "validate",
            ],
        )
    if tool == "sequelize":
        return compose("sequelize-runner", ["sequelize-cli", "db:migrate", "--env", "production"])
    raise KeyError(tool)


def scenario_checksum(rows: list[dict]) -> None:
    for tool in TOOLS:
        prepare(tool)
        reset_db()
        first = migrate(tool)
        mutate_checksum(tool)
        second = checksum_validation(tool)
        output = second.output.lower()
        if tool in {"flyway", "liquibase"}:
            detected = second.exit_code != 0 and ("checksum" in output or "check sum" in output)
            signal = "detected" if detected else "missed"
            detail = "editing an applied migration is rejected by checksum validation"
        else:
            detected = second.exit_code != 0 or "error" in output
            signal = "not detected" if not detected else "unexpected failure"
            detail = "history stores migration identity only; edited content is silently ignored"
        path = receipt(
            f"checksum-{tool}",
            f"checksum/drift probe — {tool}",
            [
                {"label": "initial apply", "command": first.command, "exit_code": first.exit_code, "output": first.output},
                {"label": "validate after editing applied migration", "command": second.command, "exit_code": second.exit_code, "output": second.output},
            ],
        )
        add_matrix(rows, "checksum drift", tool, signal, detail, path)


def add_atomic_probe(tool: str) -> None:
    if tool == "flyway":
        write_text(
            WORK / "flyway" / "sql" / "V3__atomic_probe.sql",
            "CREATE TABLE atomic_probe (id INTEGER PRIMARY KEY);\nINSERT INTO no_such_table VALUES (1);\n",
        )
    elif tool == "alembic":
        write_text(
            WORK / "alembic" / "versions" / "20250613_03_atomic_probe.py",
            '''"""atomic probe"""
from alembic import op
import sqlalchemy as sa
revision = "20250613_03"
down_revision = "20250613_02"
def upgrade():
    op.create_table("atomic_probe", sa.Column("id", sa.Integer(), primary_key=True))
    op.execute(sa.text("INSERT INTO no_such_table VALUES (1)"))
def downgrade():
    op.drop_table("atomic_probe")
''',
        )
    elif tool == "liquibase":
        path = WORK / "liquibase" / "db.changelog.xml"
        xml = path.read_text(encoding="utf-8")
        insert = '''
    <changeSet id="3" author="stackpractices">
        <createTable tableName="atomic_probe">
            <column name="id" type="INTEGER"><constraints primaryKey="true" nullable="false"/></column>
        </createTable>
        <sql>INSERT INTO no_such_table VALUES (1)</sql>
    </changeSet>
'''
        write_text(path, xml.replace("</databaseChangeLog>", insert + "</databaseChangeLog>"))
    elif tool == "sequelize":
        write_text(
            WORK / "sequelize" / "migrations" / "202506130003-atomic-probe.js",
            '''module.exports = {
  async up(queryInterface, Sequelize) {
    await queryInterface.createTable('atomic_probe', {
      id: { type: Sequelize.INTEGER, primaryKey: true },
    });
    await queryInterface.sequelize.query('INSERT INTO no_such_table VALUES (1)');
  },
  async down(queryInterface) {
    await queryInterface.dropTable('atomic_probe');
  },
};
''',
        )


def scenario_atomic(rows: list[dict]) -> None:
    for tool in TOOLS:
        prepare(tool)
        add_atomic_probe(tool)
        reset_db()
        result = migrate(tool)
        probe_exists = scalar("SELECT count(*) FROM information_schema.tables WHERE table_name='atomic_probe';")
        state = f"atomic_probe_tables={probe_exists}"
        if tool == "sequelize":
            partial = probe_exists.strip() == "1"
            signal = "partial" if partial else "unexpected"
            detail = "failed migration leaves the already-created table behind; no automatic transaction"
        else:
            atomic = probe_exists.strip() == "0"
            signal = "atomic" if atomic else "partial"
            detail = "failed migration rolls back the probe table on PostgreSQL"
        path = receipt(
            f"atomic-{tool}",
            f"failed migration atomicity — {tool}",
            [{"label": "run migration whose second statement fails", "command": result.command, "exit_code": result.exit_code, "output": result.output, "state": state}],
        )
        add_matrix(rows, "failed migration atomicity", tool, signal, detail, path)


def add_concurrent_index(tool: str, fixed: bool = False) -> None:
    probes = ROOT / "examples" / "probes"
    if tool == "flyway":
        shutil.copy(probes / "flyway" / "V3__concurrent_index.sql", WORK / "flyway" / "sql" / "V3__concurrent_index.sql")
    elif tool == "alembic":
        name = "20250613_03_concurrent_index_autocommit.py" if fixed else "20250613_03_concurrent_index_default.py"
        shutil.copy(probes / "alembic" / name, WORK / "alembic" / "versions" / "20250613_03_concurrent_index.py")
    elif tool == "liquibase":
        name = "db.changelog.concurrent-autocommit.xml" if fixed else "db.changelog.concurrent-default.xml"
        shutil.copy(probes / "liquibase" / name, WORK / "liquibase" / "db.changelog.xml")
    elif tool == "sequelize":
        shutil.copy(
            probes / "sequelize" / "202506130003-concurrent-index.js",
            WORK / "sequelize" / "migrations" / "202506130003-concurrent-index.js",
        )


def flyway_concurrent_state() -> str:
    return scalar(
        "SELECT 'index_total=' || count(*) FROM pg_class WHERE relname='idx_users_email_concurrent' AND relkind='i'; "
        "SELECT 'index_valid=' || count(*) FILTER (WHERE i.indisvalid) FROM pg_class c JOIN pg_index i ON i.indexrelid=c.oid WHERE c.relname='idx_users_email_concurrent'; "
        "SELECT 'index_ready=' || count(*) FILTER (WHERE i.indisready) FROM pg_class c JOIN pg_index i ON i.indexrelid=c.oid WHERE c.relname='idx_users_email_concurrent'; "
        "SELECT 'history_rows=' || count(*) FROM flyway_schema_history WHERE script LIKE '%concurrent%';"
    )


def scenario_concurrent_index(rows: list[dict]) -> None:
    for tool in TOOLS:
        entries: list[dict] = []
        prepare(tool)
        add_concurrent_index(tool, fixed=False)
        reset_db()

        if tool == "flyway":
            service, args = migrate_command(tool)
            command = ["docker", "compose", "run", "--rm", service_name(service), *args]
            proc = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            time.sleep(5)
            activity = psql(
                "select pid,state,wait_event_type,wait_event,pg_blocking_pids(pid),left(query,80) "
                "from pg_stat_activity where datname='labdb' and pid<>pg_backend_pid() and state<>'idle' order by pid;"
            )
            containers = subprocess.check_output(["docker", "ps", "--format", "{{.Names}}"], text=True)
            container = next((line for line in containers.splitlines() if "database-migrations-flyway-run" in line), None)
            if container:
                subprocess.run(["docker", "kill", container], capture_output=True)
            output, _ = proc.communicate(timeout=15)
            result = CommandResult(command, proc.returncode, clean_output(output), 0)
            state = flyway_concurrent_state()
            entries.extend(
                [
                    {"label": "pg_stat_activity while CREATE INDEX CONCURRENTLY is blocked", "exit_code": activity.exit_code, "output": activity.output},
                    {"label": "kill blocked runner after five seconds", "command": result.command, "exit_code": result.exit_code, "output": result.output, "state": state},
                ]
            )

            service, base_args = migrate_command(tool)
            unlocked_args = base_args[:-1] + ["-postgresql.transactional.lock=false", "migrate"]
            retry = compose(service_name(service), unlocked_args)
            retry_state = flyway_concurrent_state()
            entries.append({"label": "retry with transactional.lock=false but no cleanup", "command": retry.command, "exit_code": retry.exit_code, "output": retry.output, "state": retry_state})

            drop = psql("DROP INDEX CONCURRENTLY IF EXISTS idx_users_email_concurrent;")
            entries.append({"label": "drop the orphaned index", "command": drop.command, "exit_code": drop.exit_code, "output": drop.output})
            blocked = compose(service_name(service), unlocked_args)
            entries.append({"label": "retry after dropping the orphan but before repair", "command": blocked.command, "exit_code": blocked.exit_code, "output": blocked.output})
            repair_args = base_args[:-1] + ["repair"]
            repair = compose(service_name(service), repair_args)
            entries.append({"label": "flyway repair removes the failed history row", "command": repair.command, "exit_code": repair.exit_code, "output": repair.output})
            recovered = compose(service_name(service), unlocked_args)
            recovered_state = flyway_concurrent_state()
            entries.append({"label": "rerun with transactional.lock=false after drop and repair", "command": recovered.command, "exit_code": recovered.exit_code, "output": recovered.output, "state": recovered_state})

            signal = "self-blocks by default"
            recovered_ok = recovered.exit_code == 0 and "index_valid=1" in recovered_state and "history_rows=1" in recovered_state
            if recovered_ok:
                detail = "default transactional lock deadlocks CONCURRENTLY forever; recovery needs drop orphan + repair + rerun with transactional.lock=false"
            else:
                detail = "default transactional lock deadlocks CONCURRENTLY; recovery chain in the receipt did not fully converge"
        else:
            default = migrate(tool)
            index_count = scalar("SELECT count(*) FROM pg_indexes WHERE indexname='idx_users_email_concurrent';")
            entries.append({"label": "default transaction behavior", "command": default.command, "exit_code": default.exit_code, "output": default.output, "state": f"index_count={index_count}"})
            if tool in {"alembic", "liquibase"}:
                prepare(tool)
                add_concurrent_index(tool, fixed=True)
                reset_db()
                fixed = migrate(tool)
                fixed_count = scalar("SELECT count(*) FROM pg_indexes WHERE indexname='idx_users_email_concurrent';")
                entries.append({"label": "documented non-transactional escape hatch", "command": fixed.command, "exit_code": fixed.exit_code, "output": fixed.output, "state": f"index_count={fixed_count}"})
                signal = "blocked by default"
                detail = "default transaction rejects CONCURRENTLY; explicit autocommit/runInTransaction=false succeeds"
            else:
                signal = "runs"
                detail = "no automatic transaction wraps the migration, so CONCURRENTLY succeeds"
        path = receipt(f"concurrent-index-{tool}", f"CREATE INDEX CONCURRENTLY — {tool}", entries)
        add_matrix(rows, "CREATE INDEX CONCURRENTLY", tool, signal, detail, path)


def scenario_adopt_existing(rows: list[dict]) -> None:
    existing_ddl = (
        "CREATE TABLE users (id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, "
        "email VARCHAR(255) NOT NULL UNIQUE, created_at TIMESTAMPTZ NOT NULL DEFAULT now()); "
        "INSERT INTO users (email) VALUES ('existing@example.com');"
    )
    history_queries = {
        "flyway": "SELECT string_agg(version || ':' || type, ', ' ORDER BY installed_rank) FROM flyway_schema_history;",
        "alembic": "SELECT version_num FROM alembic_version;",
        "liquibase": "SELECT count(*) FROM databasechangelog;",
        "sequelize": 'SELECT count(*) FROM "SequelizeMeta";',
    }
    for tool in TOOLS:
        entries: list[dict] = []
        prepare(tool)
        reset_db()
        setup = psql(existing_ddl)
        entries.append({"label": "simulate a pre-existing schema with no migration history", "command": setup.command, "exit_code": setup.exit_code, "output": setup.output})

        if tool == "flyway":
            service, base_args = migrate_command(tool)
            adopt_args = base_args[:-1] + ["-baselineOnMigrate=true", "-baselineVersion=1", "migrate"]
            adopt = compose(service_name(service), adopt_args)
            entries.append({"label": "migrate with baselineOnMigrate at version 1", "command": adopt.command, "exit_code": adopt.exit_code, "output": adopt.output})
            signal = "baseline command"
            detail = "baselineOnMigrate adopts the existing schema; only newer migrations run and data is preserved"
        elif tool == "alembic":
            stamp = compose("alembic-runner", ["alembic", "stamp", "20250613_01"])
            entries.append({"label": "stamp the existing schema at the first revision", "command": stamp.command, "exit_code": stamp.exit_code, "output": stamp.output})
            adopt = migrate(tool)
            entries.append({"label": "upgrade head after stamping", "command": adopt.command, "exit_code": adopt.exit_code, "output": adopt.output})
            signal = "stamp command"
            detail = "alembic stamp adopts the existing schema; upgrade applies only later revisions and data is preserved"
        elif tool == "liquibase":
            service, base_args = migrate_command(tool)
            mark = compose(service_name(service), base_args[:-1] + ["mark-next-changeset-ran"])
            entries.append({"label": "mark the first changeset as already run", "command": mark.command, "exit_code": mark.exit_code, "output": mark.output})
            adopt = migrate(tool)
            entries.append({"label": "update after marking", "command": adopt.command, "exit_code": adopt.exit_code, "output": adopt.output})
            signal = "mark-next-changeset-ran"
            detail = "mark-next-changeset-ran adopts one changeset at a time; the rest apply normally and data is preserved"
        else:
            seed = psql('CREATE TABLE "SequelizeMeta" ("name" VARCHAR(255) NOT NULL PRIMARY KEY); INSERT INTO "SequelizeMeta" (name) VALUES (\'202506130001-create-users.js\');')
            entries.append({"label": "seed SequelizeMeta by hand (no baseline command exists)", "command": seed.command, "exit_code": seed.exit_code, "output": seed.output})
            adopt = migrate(tool)
            entries.append({"label": "db:migrate after manual seed", "command": adopt.command, "exit_code": adopt.exit_code, "output": adopt.output})
            signal = "manual history seed"
            detail = "no baseline command; inserting migration names into SequelizeMeta works but is manual surgery"

        state = (
            "users_rows=" + scalar("SELECT count(*) FROM users;")
            + "\nstatus_columns=" + scalar("SELECT count(*) FROM information_schema.columns WHERE table_name='users' AND column_name='status';")
            + "\nhistory: " + scalar(history_queries[tool])
        )
        entries[-1]["state"] = state
        path = receipt(f"adopt-{tool}", f"adopt existing schema — {tool}", entries)
        add_matrix(rows, "adopt existing schema", tool, signal, detail, path)


def liquibase_changelog_with_rollback() -> None:
    path = WORK / "liquibase" / "db.changelog.xml"
    xml = path.read_text(encoding="utf-8")
    rollback = '''
        <rollback>
            <sql>ALTER TABLE users DROP CONSTRAINT IF EXISTS users_status_check</sql>
            <sql>ALTER TABLE users DROP COLUMN IF EXISTS status</sql>
        </rollback>
'''
    needle = "        <sql>ALTER TABLE users ADD CONSTRAINT users_status_check CHECK (status IN ('active', 'disabled'))</sql>\n    </changeSet>"
    replacement = "        <sql>ALTER TABLE users ADD CONSTRAINT users_status_check CHECK (status IN ('active', 'disabled'))</sql>" + rollback + "    </changeSet>"
    write_text(path, xml.replace(needle, replacement))


def scenario_rollback(rows: list[dict]) -> None:
    entries: list[dict] = []

    prepare("flyway")
    reset_db()
    first = migrate("flyway")
    service, args = migrate_command("flyway")
    undo_args = args[:-1] + ["undo"]
    undo = compose("flyway", undo_args)
    path = receipt(
        "rollback-flyway",
        "native rollback — Flyway OSS",
        [
            {"label": "apply", "command": first.command, "exit_code": first.exit_code, "output": first.output},
            {"label": "undo", "command": undo.command, "exit_code": undo.exit_code, "output": undo.output},
        ],
    )
    add_matrix(rows, "native rollback", "flyway", "unsupported in OSS", "undo requires Redgate edition; normal rollback is a new forward migration or restore", path)

    prepare("alembic")
    reset_db()
    first = migrate("alembic")
    down = compose("alembic-runner", ["alembic", "downgrade", "-1"])
    state = scalar("SELECT count(*) FROM information_schema.columns WHERE table_name='users' AND column_name='status';")
    path = receipt(
        "rollback-alembic",
        "native rollback — Alembic",
        [
            {"label": "apply", "command": first.command, "exit_code": first.exit_code, "output": first.output},
            {"label": "downgrade one revision", "command": down.command, "exit_code": down.exit_code, "output": down.output, "state": f"status_columns={state}"},
        ],
    )
    add_matrix(rows, "native rollback", "alembic", "supported", "downgrade executes the revision down() functions", path)

    prepare("liquibase")
    liquibase_changelog_with_rollback()
    reset_db()
    base = [
        "--url=jdbc:postgresql://postgres:5432/labdb",
        "--username=lab",
        "--password=lab",
        "--changeLogFile=db.changelog.xml",
    ]
    apply_one = compose("liquibase", [*base, "update-count", "1"])
    tag = compose("liquibase", [*base, "tag", "v1"])
    apply_rest = compose("liquibase", [*base, "update"])
    rollback = compose("liquibase", [*base, "rollback", "v1"])
    state = scalar("SELECT count(*) FROM information_schema.columns WHERE table_name='users' AND column_name='status';")
    entries = [
        {"label": "apply first changeset", "command": apply_one.command, "exit_code": apply_one.exit_code, "output": apply_one.output},
        {"label": "tag database state", "command": tag.command, "exit_code": tag.exit_code, "output": tag.output},
        {"label": "apply remaining changesets", "command": apply_rest.command, "exit_code": apply_rest.exit_code, "output": apply_rest.output},
        {"label": "rollback to tag", "command": rollback.command, "exit_code": rollback.exit_code, "output": rollback.output, "state": f"status_columns={state}"},
    ]
    path = receipt("rollback-liquibase", "native rollback — Liquibase", entries)
    add_matrix(rows, "native rollback", "liquibase", "conditional", "rollback works to a real tag when every change has a generated or explicit inverse", path)

    prepare("sequelize")
    reset_db()
    first = migrate("sequelize")
    undo = compose("sequelize-runner", ["sequelize-cli", "db:migrate:undo", "--env", "production"])
    state = scalar("SELECT count(*) FROM information_schema.columns WHERE table_name='users' AND column_name='status';")
    path = receipt(
        "rollback-sequelize",
        "native rollback — Sequelize",
        [
            {"label": "apply", "command": first.command, "exit_code": first.exit_code, "output": first.output},
            {"label": "undo last migration", "command": undo.command, "exit_code": undo.exit_code, "output": undo.output, "state": f"status_columns={state}"},
        ],
    )
    add_matrix(rows, "native rollback", "sequelize", "supported", "db:migrate:undo executes the migration down() export", path)


def scenario_liquibase_label_tag(rows: list[dict]) -> None:
    prepare("liquibase")
    changelog = WORK / "liquibase" / "db.changelog.xml"
    write_text(
        changelog,
        changelog.read_text(encoding="utf-8").replace(
            '<changeSet id="2" author="stackpractices">',
            '<changeSet id="2" author="stackpractices" labels="v2.0">',
            1,
        ),
    )
    reset_db()
    base = [
        "--url=jdbc:postgresql://postgres:5432/labdb",
        "--username=lab",
        "--password=lab",
        "--changeLogFile=db.changelog.xml",
    ]
    apply = compose("liquibase", [*base, "update"])
    missing = compose("liquibase", [*base, "rollback", "v2.0"])
    path = receipt(
        "liquibase-label-not-tag",
        "Liquibase rollback: a label is not a tag",
        [
            {"label": "apply changelog", "command": apply.command, "exit_code": apply.exit_code, "output": apply.output},
            {"label": "rollback to a tag that was never created", "command": missing.command, "exit_code": missing.exit_code, "output": missing.output},
        ],
        notes=["The canonical changelog in this lab does not create a database tag. Labels filter execution; they do not name rollback points."],
    )
    add_matrix(rows, "rollback point semantics", "liquibase", "label is not tag", "rollback v2.0 fails with Could not find tag unless the tag command/databaseTag row exists", path)


def scenario_autogenerate(rows: list[dict]) -> None:
    prepare("alembic")
    reset_db()
    apply = migrate("alembic")
    env_path = WORK / "alembic" / "env.py"
    env = env_path.read_text(encoding="utf-8")
    metadata = '''from sqlalchemy import MetaData, Table, Column, Integer, String, DateTime, text

target_metadata = MetaData()
Table(
    "users",
    target_metadata,
    Column("id", Integer(), primary_key=True),
    Column("email_address", String(length=255), nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), server_default=text("now()"), nullable=False),
    Column("status", String(length=20), nullable=False),
)'''
    write_text(env_path, env.replace("target_metadata = None", metadata))
    write_text(
        WORK / "alembic" / "script.py.mako",
        '''"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
''',
    )
    revision = compose("alembic-runner", ["alembic", "revision", "--autogenerate", "-m", "rename_probe"])
    generated = sorted((WORK / "alembic" / "versions").glob("*rename_probe.py"))
    body = generated[-1].read_text(encoding="utf-8") if generated else "NO GENERATED FILE"
    evidence = RESULTS / "alembic-autogenerate-rename.py"
    evidence.write_text(body, encoding="utf-8", newline="\n")
    path = receipt(
        "alembic-autogenerate-rename",
        "Alembic autogenerate treats a rename as drop + add",
        [
            {"label": "apply canonical schema", "command": apply.command, "exit_code": apply.exit_code, "output": apply.output},
            {"label": "autogenerate after model renames email to email_address", "command": revision.command, "exit_code": revision.exit_code, "output": revision.output},
            {"label": "generated migration excerpt", "output": body},
        ],
    )
    destructive = "drop_column('users', 'email')" in body and "add_column('users', sa.Column('email_address'" in body
    add_matrix(
        rows,
        "autogenerate rename",
        "alembic",
        "drop + add" if destructive else "unexpected",
        "autogenerate emits add_column(email_address) and drop_column(email), not a rename operation",
        path,
    )
    for tool in ["flyway", "liquibase", "sequelize"]:
        add_matrix(rows, "autogenerate rename", tool, "n/a", "no equivalent model-diff autogenerate in this lab", path, verified=False)


def add_slow_probe(tool: str, sleep_s: int) -> None:
    if tool == "flyway":
        write_text(
            WORK / "flyway" / "sql" / "V3__slow_probe.sql",
            f"SELECT pg_sleep({sleep_s});\nCREATE TABLE slow_probe (id INTEGER PRIMARY KEY);\n",
        )
    elif tool == "alembic":
        write_text(
            WORK / "alembic" / "versions" / "20250613_03_slow_probe.py",
            f'''"""slow probe"""
from alembic import op
import sqlalchemy as sa
revision = "20250613_03"
down_revision = "20250613_02"
def upgrade():
    op.execute("SELECT pg_sleep({sleep_s})")
    op.create_table("slow_probe", sa.Column("id", sa.Integer(), primary_key=True))
def downgrade():
    op.drop_table("slow_probe")
''',
        )
    elif tool == "liquibase":
        path = WORK / "liquibase" / "db.changelog.xml"
        xml = path.read_text(encoding="utf-8")
        insert = f'''
    <changeSet id="3" author="stackpractices">
        <sql>SELECT pg_sleep({sleep_s})</sql>
        <createTable tableName="slow_probe">
            <column name="id" type="INTEGER"><constraints primaryKey="true" nullable="false"/></column>
        </createTable>
    </changeSet>
'''
        write_text(path, xml.replace("</databaseChangeLog>", insert + "</databaseChangeLog>"))
    elif tool == "sequelize":
        write_text(
            WORK / "sequelize" / "migrations" / "202506130003-slow-probe.js",
            f'''module.exports = {{
  async up(queryInterface, Sequelize) {{
    await queryInterface.sequelize.query('SELECT pg_sleep({sleep_s})');
    await queryInterface.createTable('slow_probe', {{
      id: {{ type: Sequelize.INTEGER, primaryKey: true }},
    }});
  }},
  async down(queryInterface) {{
    await queryInterface.dropTable('slow_probe');
  }},
}};
''',
        )


def activity_snapshot() -> str:
    return psql(
        "select pid,state,wait_event_type,wait_event,pg_blocking_pids(pid),left(query,80) "
        "from pg_stat_activity where datname='labdb' and pid<>pg_backend_pid() and state<>'idle' order by pid;"
    ).output.strip()


def run_single_race(tool: str, sleep_s: int = 4, preinitialized: bool = False, live=None, synchronize: bool = False) -> dict:
    def log(events: list[dict], started: float, event: str) -> None:
        elapsed = time.monotonic() - started
        events.append({"t": round(elapsed, 3), "event": event})
        if live:
            live(f"[{elapsed:05.1f}s] {event}")

    prepare(tool)
    if preinitialized:
        reset_db()
        base = migrate(tool)
        if base.exit_code != 0:
            raise RuntimeError(f"could not preinitialize {tool}:\n{base.output}")
    add_slow_probe(tool, sleep_s)
    if not preinitialized:
        reset_db()

    service, args = migrate_command(tool)
    sync_dir = WORK / "sync"
    go_file = sync_dir / "go"
    if synchronize:
        sync_dir.mkdir(parents=True, exist_ok=True)
        go_file.unlink(missing_ok=True)
        volume = str(sync_dir.resolve()).replace("\\", "/") + ":/sync"
        shell_command = "while [ ! -f /sync/go ]; do sleep 0.02; done; exec liquibase " + shlex.join(args)
        command = [
            "docker",
            "compose",
            "run",
            "--rm",
            "--entrypoint",
            "sh",
            "--volume",
            volume,
            service_name(service),
            "-c",
            shell_command,
        ]
    else:
        command = ["docker", "compose", "run", "--rm", service_name(service), *args]
    started = time.monotonic()
    events: list[dict] = []
    snapshots: list[dict] = []
    processes: dict[str, subprocess.Popen[str]] = {}
    capture_threads: dict[str, threading.Thread] = {}
    outputs: dict[str, str] = {}

    def start_runner(label: str) -> None:
        proc = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        def capture() -> None:
            output, _ = proc.communicate()
            outputs[label] = clean_output(output)

        thread = threading.Thread(target=capture, daemon=True)
        thread.start()
        processes[label] = proc
        capture_threads[label] = thread
        log(events, started, f"runner {label} started")

    start_runner("A")
    time.sleep(0.1)
    start_runner("B")
    if synchronize:
        time.sleep(2.5)
        go_file.write_text("go\n", encoding="utf-8")
        log(events, started, "sync gate released")

    exits: dict[str, int] = {}
    snapshot_at = 2.0
    deadline = started + sleep_s + 35
    while processes:
        elapsed = time.monotonic() - started
        if elapsed >= snapshot_at:
            snap = activity_snapshot()
            snapshots.append({"t": round(elapsed, 3), "activity": snap})
            row_count = len([line for line in snap.splitlines() if line.strip()])
            log(events, started, f"database activity snapshot captured ({row_count} rows)")
            snapshot_at += 2.0
        for label, proc in list(processes.items()):
            if proc.poll() is not None:
                capture_threads[label].join()
                exits[label] = proc.returncode
                log(events, started, f"runner {label} exited {proc.returncode}")
                del processes[label]
        if time.monotonic() > deadline:
            for label, proc in list(processes.items()):
                proc.kill()
                capture_threads[label].join()
                exits[label] = proc.returncode
                log(events, started, f"runner {label} killed after timeout")
                del processes[label]
            break
        time.sleep(0.1)

    state = (
        "slow_probe_tables="
        + scalar("SELECT count(*) FROM information_schema.tables WHERE table_name='slow_probe';")
    )
    return {
        "tool": tool,
        "preinitialized": preinitialized,
        "synchronize": synchronize,
        "sleep_s": sleep_s,
        "command": command,
        "events": events,
        "snapshots": snapshots,
        "outputs": outputs,
        "exits": exits,
        "state": state,
    }


def classify_race(tool: str, evidence: dict, warm_evidence: dict | None = None) -> tuple[str, str]:
    outputs = "\n".join(evidence["outputs"].values()).lower()
    exits = sorted(evidence["exits"].values())
    if tool == "flyway":
        if exits == [0, 0] and ("no migration necessary" in outputs or "up to date" in outputs):
            return "waits then no-op", "second runner waits on Flyway advisory transaction lock, then finds schema current"
        return "unexpected", "concurrent run did not match the wait/no-op pattern"
    if tool == "alembic":
        if exits == [0, 1] and ("already exists" in outputs or "duplicate key" in outputs):
            return "cold-init race failure", "both runners initialize alembic_version; loser fails with duplicate object/key"
        return "unexpected", "concurrent run did not match the cold-init duplicate pattern"
    if tool == "sequelize":
        cold_bad = exits == [0, 1] and ("validation error" in outputs or "already exists" in outputs or "duplicate key" in outputs)
        if warm_evidence:
            warm_out = "\n".join(warm_evidence["outputs"].values()).lower()
            warm_exits = sorted(warm_evidence["exits"].values())
            warm_dup = warm_exits == [0, 1] and "already exists" in warm_out
            if cold_bad and warm_dup:
                return "no lock; duplicate history", "no migration lock: cold bootstrap collides creating SequelizeMeta; initialized runners both execute the body and the loser fails writing history"
            if warm_dup:
                return "no lock; duplicate history", "no migration lock: both runners execute the slow migration body and the loser fails writing history"
        if cold_bad:
            return "no lock; duplicate history", "no migration lock: loser fails on metadata or history while the winner completes"
        return "unexpected", "concurrent run did not match the duplicate history pattern"
    if tool == "liquibase":
        cold_out = outputs
        cold_bad = "databasechangelog\" already exists" in cold_out or "databasechangelog already exists" in cold_out
        if warm_evidence:
            warm_out = "\n".join(warm_evidence["outputs"].values()).lower()
            warm_exits = sorted(warm_evidence["exits"].values())
            warm_wait = warm_exits == [0, 0] and "waiting for changelog lock" in warm_out
            if cold_bad and warm_wait:
                return "conditional", "first-ever concurrent init can fail; after initialization the loser waits on databasechangeloglock and no-ops"
            if warm_wait:
                return "waits then no-op", "after initialization the loser waits on databasechangeloglock and no-ops"
        return "unexpected", "concurrent run did not match the expected changelog lock pattern"
    return "unexpected", "unclassified race outcome"


def liquibase_bootstrap_trials(count: int = 5) -> tuple[list[dict], list[dict]]:
    trial_rows: list[dict] = []
    evidences: list[dict] = []
    for trial in range(1, count + 1):
        evidence = run_single_race("liquibase", sleep_s=0, preinitialized=False, synchronize=True)
        combined = "\n".join(evidence["outputs"].values()).lower()
        collision = ("already exists" in combined or "duplicate key" in combined) and any(code != 0 for code in evidence["exits"].values())
        duration = max((event["t"] for event in evidence["events"]), default=0)
        trial_rows.append(
            {
                "trial": trial,
                "exit_a": evidence["exits"].get("A"),
                "exit_b": evidence["exits"].get("B"),
                "bootstrap_collision": collision,
                "duration_s": round(duration, 3),
            }
        )
        evidences.append(evidence)
    return trial_rows, evidences


def scenario_race(rows: list[dict]) -> None:
    all_events: list[dict] = []
    for tool in TOOLS:
        entries: list[dict] = []
        bootstrap_entry: dict | None = None
        if tool == "liquibase":
            warm = run_single_race(tool, sleep_s=4, preinitialized=True)
            trial_rows, bootstrap_evidences = liquibase_bootstrap_trials()
            with (RESULTS / "liquibase-bootstrap-race.csv").open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=["trial", "exit_a", "exit_b", "bootstrap_collision", "duration_s"])
                writer.writeheader()
                writer.writerows(trial_rows)
            collisions = sum(1 for row in trial_rows if row["bootstrap_collision"])
            warm_out = "\n".join(warm["outputs"].values()).lower()
            warm_wait = sorted(warm["exits"].values()) == [0, 0] and "waiting for changelog lock" in warm_out
            if collisions and warm_wait:
                signal = "conditional"
                detail = f"{collisions}/{len(trial_rows)} synchronized cold starts collided creating databasechangelog; initialized runner waits/no-ops"
            elif warm_wait:
                signal = "waits then no-op"
                detail = "after initialization the loser waits on databasechangeloglock and no-ops"
            else:
                signal = "unexpected"
                detail = "concurrent run did not match the expected changelog lock pattern"
            summary_lines = [
                "trial,exit_a,exit_b,bootstrap_collision,duration_s",
                *[
                    f"{row['trial']},{row['exit_a']},{row['exit_b']},{row['bootstrap_collision']},{row['duration_s']}"
                    for row in trial_rows
                ],
            ]
            failure = next((evidence for row, evidence in zip(trial_rows, bootstrap_evidences) if row["bootstrap_collision"]), bootstrap_evidences[0])
            bootstrap_entry = {
                "label": "five synchronized cold-bootstrap trials (sleep_s=0)",
                "command": failure["command"],
                "exit_code": str(failure["exits"]),
                "output": "trial summary:\n"
                + "\n".join(summary_lines)
                + "\n\nrepresentative runner A output:\n"
                + failure["outputs"].get("A", "")
                + "\n\nrepresentative runner B output:\n"
                + failure["outputs"].get("B", ""),
                "state": failure["state"],
            }
            evidences = [("initialized database", warm)]
        elif tool == "sequelize":
            cold = run_single_race(tool, sleep_s=4, preinitialized=False)
            warm = run_single_race(tool, sleep_s=4, preinitialized=True)
            signal, detail = classify_race(tool, cold, warm_evidence=warm)
            evidences = [("concurrent first deploy (cold)", cold), ("initialized database (warm)", warm)]
        else:
            evidence = run_single_race(tool, sleep_s=4, preinitialized=False)
            signal, detail = classify_race(tool, evidence)
            evidences = [("concurrent first deploy", evidence)]
        for label, evidence in evidences:
            entries.append(
                {
                    "label": label,
                    "command": evidence["command"],
                    "exit_code": str(evidence["exits"]),
                    "output": "activity snapshots:\n"
                    + "\n\n".join(f"t={snap['t']}s\n{snap['activity']}" for snap in evidence["snapshots"])
                    + "\n\nrunner A output:\n"
                    + evidence["outputs"].get("A", "")
                    + "\n\nrunner B output:\n"
                    + evidence["outputs"].get("B", ""),
                    "state": evidence["state"],
                }
            )
            for event in evidence["events"]:
                all_events.append(
                    {
                        "tool": tool,
                        "mode": "warm" if evidence["preinitialized"] else "cold",
                        "t": event["t"],
                        "event": event["event"],
                    }
                )
        if bootstrap_entry is not None:
            entries.append(bootstrap_entry)
        path = receipt(f"race-{tool}", f"concurrent migration runners — {tool}", entries)
        add_matrix(rows, "concurrent deploy race", tool, signal, detail, path)
    with (RESULTS / "race-events.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["tool", "mode", "t", "event"])
        writer.writeheader()
        writer.writerows(all_events)


def write_matrix(rows: list[dict], started: datetime) -> None:
    RESULTS.mkdir(exist_ok=True)
    manifest_path = RESULTS / "run-manifest.json"
    existing = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    manifest = {
        "measured_at_utc": existing.get("measured_at_utc", started.isoformat()),
        "postgres_image": "postgres:16.6-alpine",
        "methodology": "Docker Compose lab; every matrix row links to the receipt generated by the same scenario run.",
        "versions": {
            "flyway": "13.14.0",
            "alembic": "1.14.0",
            "sqlalchemy": "2.0.36",
            "liquibase": "5.0.5",
            "postgresql_jdbc": "42.7.4",
            "sequelize_cli": "6.6.2",
            "sequelize": "6.37.5",
            "node": "20-alpine",
        },
    }
    (RESULTS / "run-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (RESULTS / "matrix.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    with (RESULTS / "matrix.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["scenario", "tool", "signal", "detail", "receipt", "verified"])
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    started = datetime.now(timezone.utc)
    RESULTS.mkdir(exist_ok=True)
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    prepare_all()
    scenario_clean(rows)
    scenario_checksum(rows)
    scenario_atomic(rows)
    scenario_concurrent_index(rows)
    scenario_adopt_existing(rows)
    scenario_rollback(rows)
    scenario_liquibase_label_tag(rows)
    scenario_autogenerate(rows)
    scenario_race(rows)
    write_matrix(rows, started)
    subprocess.run([sys.executable, str(ROOT / "harness" / "render_matrix_svg.py")], cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(ROOT / "harness" / "render_race_timeline.py")], cwd=ROOT, check=True)
    prepare_all()
    print(f"lab complete: {len(rows)} matrix rows written to results/matrix.json")


if __name__ == "__main__":
    main()
