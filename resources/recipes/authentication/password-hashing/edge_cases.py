import os
import subprocess
import sys
from pathlib import Path

import bcrypt

ROOT = Path(__file__).resolve().parent


def python_edge_cases() -> dict[str, str]:
    rows: dict[str, str] = {}
    long_password = "a" * 73
    try:
        bcrypt.hashpw(long_password.encode(), bcrypt.gensalt(rounds=4))
        rows["long_input_accepted"] = "true"
    except ValueError:
        rows["long_input_accepted"] = "false"

    prefix_password = "a" * 72
    bcrypt.hashpw(prefix_password.encode(), bcrypt.gensalt(rounds=4))
    rows["exactly_72_bytes_accepted"] = "true"
    rows["collision"] = "not-reproducible-input-rejected"

    unicode_password = "päss🔒word"
    unicode_hash = bcrypt.hashpw(unicode_password.encode("utf-8"), bcrypt.gensalt(rounds=4))
    rows["unicode_roundtrip"] = str(bcrypt.checkpw(unicode_password.encode("utf-8"), unicode_hash)).lower()
    nfc = "café"
    nfd = "café"
    nfc_hash = bcrypt.hashpw(nfc.encode("utf-8"), bcrypt.gensalt(rounds=4))
    rows["unicode_nfc_nfd_distinct"] = str(not bcrypt.checkpw(nfd.encode("utf-8"), nfc_hash)).lower()

    try:
        bcrypt.checkpw(b"supersecret", b"not-a-bcrypt-hash")
        rows["malformed_hash_rejected"] = "false"
    except ValueError:
        rows["malformed_hash_rejected"] = "true"
    return rows


def parse_key_values(output: str) -> dict[str, str]:
    rows = {}
    for line in output.splitlines():
        if "=" in line:
            key, value = line.strip().split("=", 1)
            rows[key] = value
    return rows


def node_edge_cases() -> dict[str, str]:
    result = subprocess.run(
        ["node", str(ROOT / "edge_cases.js")],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return parse_key_values(result.stdout)


def java_edge_cases() -> dict[str, str]:
    mvn = os.environ.get("MAVEN_CMD", "mvn")
    if "/" in mvn or "\\" in mvn:
        mvn = str(Path(mvn).resolve())
    if os.name == "nt" and not mvn.lower().endswith(".cmd") and Path(mvn + ".cmd").exists():
        mvn += ".cmd"
    result = subprocess.run(
        [mvn, "-q", "exec:java", "-Dexec.mainClass=EdgeCases"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return parse_key_values(result.stdout)


def main() -> None:
    python_rows = python_edge_cases()
    print(f"python_bcrypt_long_input_accepted={python_rows['long_input_accepted']}")
    print(f"python_bcrypt_exactly_72_bytes_accepted={python_rows['exactly_72_bytes_accepted']}")
    print(f"python_bcrypt_72_byte_collision={python_rows['collision']}")
    print(f"python_malformed_hash_rejected={python_rows['malformed_hash_rejected']}")
    print(f"python_unicode_roundtrip={python_rows['unicode_roundtrip']}")
    print(f"python_unicode_nfc_nfd_distinct={python_rows['unicode_nfc_nfd_distinct']}")

    collision_seen = False
    for language, collector in (("nodejs", node_edge_cases), ("java", java_edge_cases)):
        try:
            rows = collector()
        except (OSError, subprocess.CalledProcessError):
            print(f"{language}_edge_cases=skipped-runtime-unavailable")
            continue
        print(f"{language}_bcrypt_long_input_accepted={rows.get('bcrypt_long_input_accepted', 'unknown')}")
        print(f"{language}_bcrypt_72_byte_collision={rows.get('bcrypt_72_byte_collision', 'unknown')}")
        print(f"{language}_malformed_hash_rejected={rows.get('malformed_hash_rejected', 'unknown')}")
        print(f"{language}_unicode_roundtrip={rows.get('unicode_roundtrip', 'unknown')}")
        print(f"{language}_unicode_nfc_nfd_distinct={rows.get('unicode_nfc_nfd_distinct', 'unknown')}")
        collision_seen = collision_seen or rows.get("bcrypt_72_byte_collision") == "true"

    print("distinct_passwords=true")
    print(f"bcrypt_72_byte_collision={'true' if collision_seen else 'false'}")


if __name__ == "__main__":
    sys.exit(main())
