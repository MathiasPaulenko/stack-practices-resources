#!/usr/bin/env python3
"""Verify Kafka SASL authentication and ACL authorization with negative controls."""

import argparse
import secrets
import subprocess
import time
from pathlib import Path

from kafka_lab import RESULTS, KAFKA_BIN, run, update_experiment, write_csv, write_transcript

ROOT = Path(__file__).resolve().parents[1]
SECURITY_DIR = ROOT / "security"
RUNTIME_DIR = SECURITY_DIR / "runtime"
COMPOSE_FILE = SECURITY_DIR / "docker-compose.yml"
CONTAINER = "kafka-security-lab"
BOOTSTRAP = "kafka-security:19094"
TOPIC = "security-contract"
GROUP = "alice-verify"
ADMIN = ["--bootstrap-server", BOOTSTRAP, "--command-config", "/etc/kafka/secrets/admin.properties"]


def compose(*args, check=True):
    return run(["docker", "compose", "-p", "kafka-security-lab", "-f", COMPOSE_FILE, *args], check=check, cwd=SECURITY_DIR)


def write_runtime_credentials():
    """Generate throwaway credentials for one local verification run."""
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    passwords = {user: secrets.token_urlsafe(18) for user in ("admin", "alice", "bob")}
    wrong = secrets.token_urlsafe(18)
    jaas = f'''KafkaServer {{
    org.apache.kafka.common.security.plain.PlainLoginModule required
    username="admin"
    password="{passwords["admin"]}"
    user_admin="{passwords["admin"]}"
    user_alice="{passwords["alice"]}"
    user_bob="{passwords["bob"]}";
}};
'''
    (RUNTIME_DIR / "broker_jaas.conf").write_text(jaas, encoding="utf-8")
    for user, password in passwords.items():
        config = f'''security.protocol=SASL_PLAINTEXT
sasl.mechanism=PLAIN
sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required username="{user}" password="{password}";
'''
        (RUNTIME_DIR / f"{user}.properties").write_text(config, encoding="utf-8")
    bad = f'''security.protocol=SASL_PLAINTEXT
sasl.mechanism=PLAIN
sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule required username="alice" password="{wrong}";
'''
    (RUNTIME_DIR / "alice_bad.properties").write_text(bad, encoding="utf-8")
    (RUNTIME_DIR / "plain.properties").write_text(
        "security.protocol=PLAINTEXT\nrequest.timeout.ms=3000\ndefault.api.timeout.ms=4000\n",
        encoding="utf-8",
    )


def cli(script, args, input_text=None, timeout=12):
    cmd = ["docker", "exec"]
    if input_text is not None:
        cmd.append("-i")
    cmd.extend([CONTAINER, f"{KAFKA_BIN}/{script}", *args])
    try:
        proc = subprocess.run(cmd, input=input_text, text=True, capture_output=True, timeout=timeout)
        output = "\n".join(part for part in (proc.stdout, proc.stderr) if part).strip()
        return proc.returncode, output
    except subprocess.TimeoutExpired as exc:
        chunks = []
        for part in (exc.stdout, exc.stderr):
            if part:
                chunks.append(part.decode() if isinstance(part, bytes) else str(part))
        return 124, "\n".join(chunks).strip() or f"timed out after {timeout}s"


def compact(output, limit=2200):
    if len(output) <= limit:
        return output
    tokens = (
        "Created topic", "Adding ACLs", "principal=", "Exception", "ERROR", "WARN",
        "Processed a total", "alice-write", "disconnected", "Invalid username or password",
        "Not authorized", "Timed out",
    )
    lines = [line for line in output.splitlines() if any(token in line for token in tokens)]
    return "\n".join(lines or output.splitlines()[-20:])[-limit:]


def wait_for_cluster(timeout=45):
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        code, output = cli("kafka-topics.sh", ["--list", *ADMIN], timeout=6)
        if code == 0:
            return
        last = output
        time.sleep(1)
    raise RuntimeError(f"security lab did not become ready: {last}")


def add_result(results, transcript, check, command, expected, passed, observed, output):
    results.append({"check": check, "expected": expected, "observed": observed, "passed": bool(passed)})
    transcript.extend([
        f"$ {command}",
        f"expected: {expected}",
        f"observed: {observed}; passed={bool(passed)}",
        compact(output) or "(no output)",
        "",
    ])


def verify_security():
    write_runtime_credentials()
    run(["docker", "rm", "-f", CONTAINER], check=False)
    compose("down", "-v", "--remove-orphans", check=False)
    compose("up", "-d")
    wait_for_cluster()

    results = []
    transcript = [
        "Kafka security verification drill",
        "Image: apache/kafka:4.4.0; one combined KRaft node; SASL/PLAIN over PLAINTEXT for local mechanism verification only",
        "Credentials are generated into security/runtime/ for the run and are not committed.",
        "",
    ]

    code, output = cli(
        "kafka-topics.sh",
        ["--create", *ADMIN, "--topic", TOPIC, "--partitions", "1", "--replication-factor", "1"],
    )
    passed = code == 0 and "Created topic" in output
    add_result(
        results, transcript, "admin creates test topic",
        "kafka-topics.sh --create --topic security-contract (as User:admin)",
        "super user can create the test topic", passed,
        "topic created" if passed else "topic creation failed", output,
    )

    code, output = cli(
        "kafka-topics.sh",
        ["--list", "--bootstrap-server", BOOTSTRAP, "--command-config", "/etc/kafka/secrets/plain.properties"],
    )
    passed = code != 0 and "Timed out" in output
    add_result(
        results, transcript, "unauthenticated plaintext metadata request",
        "kafka-topics.sh --list with security.protocol=PLAINTEXT",
        "request is rejected or never receives usable metadata", passed,
        "metadata request timed out without authentication" if passed else "unexpected metadata response", output,
    )

    code, output = cli(
        "kafka-console-producer.sh",
        ["--bootstrap-server", BOOTSTRAP, "--command-config", "/etc/kafka/secrets/alice_bad.properties", "--topic", TOPIC],
        input_text="invalid-credential-probe\n",
    )
    passed = "Invalid username or password" in output or "SaslAuthenticationException" in output
    add_result(
        results, transcript, "invalid credential write",
        "kafka-console-producer.sh as alice with a wrong password",
        "SASL authentication fails visibly", passed,
        "invalid username or password" if passed else "authentication failure not observed", output,
    )

    for user in ("alice", "bob"):
        code, output = cli(
            "kafka-console-producer.sh",
            ["--bootstrap-server", BOOTSTRAP, "--command-config", f"/etc/kafka/secrets/{user}.properties", "--topic", TOPIC],
            input_text=f"{user}-before-acl\n",
        )
        passed = "TopicAuthorizationException" in output or "Not authorized to access topics" in output
        add_result(
            results, transcript, f"{user} write before ACL",
            f"kafka-console-producer.sh as {user} before topic ACLs",
            "valid identity without topic ACL cannot write", passed,
            "TopicAuthorizationException" if passed else "write was not denied", output,
        )

    code, output = cli(
        "kafka-acls.sh",
        [*ADMIN, "--add", "--allow-principal", "User:alice", "--operation", "Write", "--operation", "Describe", "--topic", TOPIC],
    )
    passed = code == 0 and "operation=WRITE" in output
    add_result(
        results, transcript, "grant alice write ACL",
        "kafka-acls.sh --add User:alice WRITE+DESCRIBE topic",
        "admin can grant least-privilege write access", passed,
        "WRITE and DESCRIBE ACLs added" if passed else "ACL grant failed", output,
    )

    code, output = cli(
        "kafka-console-producer.sh",
        ["--bootstrap-server", BOOTSTRAP, "--command-config", "/etc/kafka/secrets/alice.properties", "--topic", TOPIC],
        input_text="alice-write\n",
    )
    passed = code == 0 and "Exception" not in output and "ERROR" not in output
    add_result(
        results, transcript, "authorized write after ACL",
        "kafka-console-producer.sh as alice after WRITE ACL",
        "write is accepted for the authorized principal", passed,
        "write accepted without producer error" if passed else "write still failed", output,
    )

    consumer_args = [
        "--bootstrap-server", BOOTSTRAP, "--command-config", "/etc/kafka/secrets/alice.properties",
        "--topic", TOPIC, "--from-beginning", "--group", GROUP, "--max-messages", "1",
    ]
    code, output = cli("kafka-console-consumer.sh", consumer_args)
    passed = "GroupAuthorizationException" in output or "Not authorized to access group" in output
    add_result(
        results, transcript, "authorized writer consume before group ACL",
        "kafka-console-consumer.sh as alice before group READ ACL",
        "topic access alone does not authorize the consumer group", passed,
        "GroupAuthorizationException" if passed else "group access was not denied", output,
    )

    for resource_args, label in (
        (["--operation", "Read", "--operation", "Describe", "--topic", TOPIC], "topic read"),
        (["--operation", "Read", "--operation", "Describe", "--group", GROUP], "group read"),
    ):
        code, output = cli("kafka-acls.sh", [*ADMIN, "--add", "--allow-principal", "User:alice", *resource_args])
        if code != 0 or ("Adding ACLs" not in output and "already exists" not in output):
            raise RuntimeError(f"could not grant {label} ACL: {output}")
        transcript.extend([f"$ kafka-acls.sh grant {label}", compact(output) or "(no output)", ""])

    code, output = cli("kafka-console-consumer.sh", consumer_args)
    passed = "alice-write" in output and "Processed a total of 1 messages" in output
    add_result(
        results, transcript, "authorized consume after topic and group ACLs",
        "kafka-console-consumer.sh as alice after topic+group READ ACLs",
        "consumer reads the record written by the same authorized identity", passed,
        "one message consumed" if passed else "authorized consume failed", output,
    )

    code, output = cli("kafka-acls.sh", [*ADMIN, "--list", "--topic", TOPIC])
    passed = code == 0 and "User:alice" in output
    add_result(
        results, transcript, "inspect final ACL surface",
        "kafka-acls.sh --list --topic security-contract",
        "operator can inspect exact principals and operations", passed,
        "alice ACLs visible" if passed else "ACL list missing alice", output,
    )

    write_transcript("security-verification.txt", [line.rstrip().replace("	", "  ") for line in transcript])
    write_csv(RESULTS / "security-summary.csv", results)
    passed_count = sum(1 for row in results if row["passed"])
    update_experiment(
        "securityVerification",
        {
            "mode": "single-node SASL_PLAINTEXT mechanism/ACL verification lab",
            "mechanism": "PLAIN over PLAINTEXT inside local Docker; verifies authentication and authorization controls only, not production transport encryption",
            "topic": TOPIC,
            "consumerGroup": GROUP,
            "checks": results,
            "passed": passed_count,
            "total": len(results),
            "transcript": "results/transcripts/security-verification.txt",
        },
    )
    return passed_count, len(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep-up", action="store_true", help="leave the security lab container running")
    args = parser.parse_args()
    try:
        passed, total = verify_security()
    finally:
        if not args.keep_up:
            compose("down", check=False)
    print(f"security verification passed {passed}/{total} checks")
    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
