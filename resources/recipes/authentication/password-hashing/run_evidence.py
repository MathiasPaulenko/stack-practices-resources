import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"


def run(command: list[str]) -> str:
    result = subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return result.stdout.strip()


def java_command(main_class: str, args: str = "") -> list[str]:
    mvn = os.environ.get("MAVEN_CMD", "mvn")
    if "/" in mvn or "\\" in mvn:
        mvn = str(Path(mvn).resolve())
    if os.name == "nt" and not mvn.lower().endswith(".cmd") and Path(mvn + ".cmd").exists():
        mvn += ".cmd"
    command = [mvn, "-q", "exec:java", f"-Dexec.mainClass={main_class}"]
    if args:
        command.append(f"-Dexec.args={args}")
    return command


def redact_hash(value: str) -> str:
    if value.startswith("$argon2id$"):
        parts = value.split("$")
        if len(parts) == 6:
            return "$".join(parts[:4]) + "$<salt>$<hash>"
    return re.sub(r"[A-Za-z0-9+/=.]{16,}", "<embedded-secretless-hash>", value)


def bool_text(value: bool) -> str:
    return "true" if value else "false"


def migration_rows() -> list[str]:
    lines = []
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        implementations = [
            ("python", [sys.executable, str(ROOT / "migration_demo.py"), "--output", str(temp / "python.json")], temp / "python.json"),
            ("nodejs", ["node", str(ROOT / "migration_demo.js"), "--output", str(temp / "node.json")], temp / "node.json"),
            ("java", java_command("MigrationDemo", f"--output {temp / 'java.json'}"), temp / "java.json"),
        ]
        for language, command, output in implementations:
            run(command)
            data = json.loads(output.read_text(encoding="utf-8"))
            lines.append(
                f"{language}: legacy_verified={bool_text(data['legacy_verified'])} "
                f"migrated_format={redact_hash(data['migrated_format'])} "
                f"wrong_password_rejected={bool_text(data['wrong_password_rejected'])} "
                f"missing_user_dummy_verify={bool_text(data['missing_user_dummy_verify'])}"
            )
    return lines


def main() -> None:
    OUT.mkdir(exist_ok=True)
    vector_sections = [
        ("python", run([sys.executable, str(ROOT / "verify_vectors.py")])),
        ("nodejs", run(["node", str(ROOT / "verify_vectors.js")])),
        ("java", run(java_command("VerifyVectors"))),
    ]
    verification = []
    for language, output in vector_sections:
        verification.append(f"[{language}]")
        verification.extend(output.splitlines())
    (OUT / "verification-transcript.txt").write_text("\n".join(verification) + "\n", encoding="utf-8")

    edge_output = run([sys.executable, str(ROOT / "edge_cases.py")])
    (OUT / "edge-cases.txt").write_text(edge_output + "\n", encoding="utf-8")

    migration = migration_rows()
    (OUT / "migration-transcript.txt").write_text("\n".join(migration) + "\n", encoding="utf-8")

    quickstart_lines = []
    quickstarts = [
        ("python", [sys.executable, str(ROOT / "examples" / "quickstart.py")]),
        ("nodejs", ["node", str(ROOT / "examples" / "quickstart.js")]),
        ("java", java_command("Quickstart")),
    ]
    for language, command in quickstarts:
        quickstart_lines.append(f"[{language}]")
        quickstart_lines.extend(run(command).splitlines())
    (OUT / "quickstart-output.txt").write_text('\n'.join(quickstart_lines) + '\n', encoding="utf-8")

    example_lines = []
    examples = [
        ("python bcrypt", [sys.executable, str(ROOT / "hash_bcrypt.py")]),
        ("python argon2id", [sys.executable, str(ROOT / "hash_argon2.py")]),
        ("python pbkdf2", [sys.executable, str(ROOT / "hash_pbkdf2.py")]),
        ("nodejs bcrypt", ["node", str(ROOT / "hash_bcrypt.js")]),
        ("nodejs argon2id", ["node", str(ROOT / "hash_argon2.js")]),
        ("nodejs pbkdf2", ["node", str(ROOT / "hash_pbkdf2.js")]),
        ("java bcrypt", java_command("HashBcrypt")),
        ("java argon2id", java_command("HashArgon2")),
        ("java pbkdf2", java_command("HashPBKDF2")),
    ]
    for label, command in examples:
        example_lines.append(f"[{label}]")
        example_lines.extend(run(command).splitlines())
    (OUT / "example-output.txt").write_text("\n".join(example_lines) + "\n", encoding="utf-8")
    print(f"wrote evidence transcripts in {OUT}")


if __name__ == "__main__":
    main()
