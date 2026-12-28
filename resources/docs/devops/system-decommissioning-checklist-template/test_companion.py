#!/usr/bin/env python3
"""Stdlib test suite for the decommissioning companion scripts."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import analyze_access_log
import scan_decommission

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "decommission-inventory.json"
CLEAN_FIXTURE = ROOT / "fixtures" / "decommission-inventory-clean.json"
LOG_FIXTURE = ROOT / "fixtures" / "access-log.jsonl"


class ScanDecommissionTests(unittest.TestCase):
    def test_nxdomain_without_answers_is_clean(self) -> None:
        critical, review, clean = scan_decommission.scan_dns(
            [{"name": "legacy-auth-service.internal", "status": "NXDOMAIN", "answers": []}],
            "legacy-auth-service",
        )
        self.assertEqual([], critical)
        self.assertEqual([], review)
        self.assertEqual(1, len(clean))

    def test_noerror_empty_answer_needs_other_record_types_checked(self) -> None:
        critical, review, clean = scan_decommission.scan_dns(
            [{"name": "legacy-auth-service.internal", "status": "NOERROR", "answers": []}],
            "legacy-auth-service",
        )
        self.assertEqual([], critical)
        self.assertEqual([], clean)
        self.assertEqual(1, len(review))
        self.assertIn("other record types", review[0])

    def test_dns_answer_is_critical(self) -> None:
        critical, _, _ = scan_decommission.scan_dns(
            [{"name": "legacy-auth-service.internal", "status": "NOERROR", "answers": ["10.0.0.8"]}],
            "legacy-auth-service",
        )
        self.assertEqual(1, len(critical))
        self.assertIn("still resolves", critical[0])

    def test_inconclusive_dns_goes_to_review(self) -> None:
        critical, review, clean = scan_decommission.scan_dns(
            [{"name": "legacy-auth-service.internal", "status": "SERVFAIL", "answers": []}],
            "legacy-auth-service",
        )
        self.assertEqual([], critical)
        self.assertEqual([], clean)
        self.assertEqual(1, len(review))

    def test_fixture_fails_with_expected_counts(self) -> None:
        inventory = json.loads(FIXTURE.read_text(encoding="utf-8"))
        findings = scan_decommission.scan_inventory(inventory, "legacy-auth-service")
        self.assertEqual(6, len(findings["critical"]))
        self.assertEqual(1, len(findings["review"]))
        self.assertEqual(1, len(findings["retained"]))
        self.assertEqual(2, len(findings["clean"]))
        self.assertEqual(1, scan_decommission.exit_code(findings))

    def test_clean_fixture_passes_closeout(self) -> None:
        inventory = json.loads(CLEAN_FIXTURE.read_text(encoding="utf-8"))
        findings = scan_decommission.scan_inventory(inventory, "legacy-auth-service")
        self.assertEqual([], findings["critical"])
        self.assertEqual([], findings["review"])
        self.assertEqual(1, len(findings["retained"]))
        self.assertEqual(9, len(findings["clean"]))
        self.assertEqual(0, scan_decommission.exit_code(findings))

    def test_inventory_service_mismatch_exits_3_with_both_names(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "scan_decommission.py",
                "--service",
                "legacy-auth-servcie",
                "--inventory",
                "fixtures/decommission-inventory.json",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(3, result.returncode)
        self.assertIn("legacy-auth-servcie", result.stderr)
        self.assertIn("legacy-auth-service", result.stderr)
        self.assertIn("does not match", result.stderr)

    def test_service_absent_from_inventory_is_review_not_pass(self) -> None:
        inventory = {
            "schemaVersion": 1,
            "dns": [
                {"name": "unrelated-service.internal.example.com", "status": "NXDOMAIN", "answers": []},
            ],
            "resources": [
                {
                    "type": "ec2",
                    "id": "i-unrelated",
                    "state": "terminated",
                    "service": "unrelated-service",
                    "disposition": "retire",
                },
            ],
        }
        findings = scan_decommission.scan_inventory(inventory, "legacy-auth-service")
        self.assertEqual([], findings["critical"])
        self.assertEqual([], findings["retained"])
        self.assertEqual([], findings["clean"])
        self.assertEqual(1, len(findings["review"]))
        self.assertIn(
            "service legacy-auth-service appears nowhere in this inventory",
            findings["review"][0],
        )
        self.assertIn("check for typos or wrong export", findings["review"][0])
        self.assertEqual(2, scan_decommission.exit_code(findings))
        report = scan_decommission.render_report("legacy-auth-service", Path("inventory.json"), findings)
        self.assertIn("service legacy-auth-service appears nowhere in this inventory", report)

    def test_cli_output_is_deterministic(self) -> None:
        expected = (ROOT / "scan-output.txt").read_text(encoding="utf-8").strip()
        result = subprocess.run(
            [
                sys.executable,
                "scan_decommission.py",
                "--service",
                "legacy-auth-service",
                "--inventory",
                "fixtures/decommission-inventory.json",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(1, result.returncode)
        self.assertEqual(expected, result.stdout.strip())

    def test_clean_cli_output_is_deterministic(self) -> None:
        expected = (ROOT / "scan-output-clean.txt").read_text(encoding="utf-8").strip()
        result = subprocess.run(
            [
                sys.executable,
                "scan_decommission.py",
                "--service",
                "legacy-auth-service",
                "--inventory",
                "fixtures/decommission-inventory-clean.json",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, result.returncode)
        self.assertEqual(expected, result.stdout.strip())


class AnalyzeAccessLogTests(unittest.TestCase):
    def test_explicit_client_id_wins_over_fingerprint(self) -> None:
        entry = {"ip": "10.0.0.1", "user_agent": "agent", "client_id": "finance-batch"}
        self.assertEqual("finance-batch", analyze_access_log.client_key(entry))

    def test_fingerprint_is_stable(self) -> None:
        entry = {"ip": "10.6.2.19", "user_agent": "Microsoft Excel/16.0", "client_id": ""}
        self.assertEqual(analyze_access_log.client_key(entry), analyze_access_log.client_key(dict(entry)))
        self.assertTrue(analyze_access_log.client_key(entry).startswith("unknown-"))

    def test_fixture_groups_hidden_consumers(self) -> None:
        entries = [json.loads(line) for line in LOG_FIXTURE.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = analyze_access_log.analyze(entries)
        by_client = {row["client"]: row for row in rows}
        self.assertEqual(5, by_client["unknown-32d71a486b"]["requests"])
        self.assertEqual(4, by_client["uptime-checker"]["requests"])
        self.assertEqual(3, by_client["finance-batch"]["requests"])
        self.assertEqual(1, by_client["unknown-d1516928c6"]["requests"])

    def test_cli_output_is_deterministic(self) -> None:
        expected = (ROOT / "access-log-analysis.txt").read_text(encoding="utf-8").strip()
        result = subprocess.run(
            [sys.executable, "analyze_access_log.py", "fixtures/access-log.jsonl"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(0, result.returncode)
        self.assertEqual(expected, result.stdout.strip())


class DocumentationFixtureTests(unittest.TestCase):
    def test_failure_cases_csv_has_four_cited_cases(self) -> None:
        lines = (ROOT / "failure-cases.csv").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(5, len(lines))
        self.assertIn("consulted_at", lines[0])
        self.assertIn("https://raygun.com/blog/taking-down-ingestion-api-postmortem/", lines[1])
        self.assertIn("https://techblog.realtor.com/sunset-legacy-api/", lines[2])
        self.assertIn("linkedin.com/blog/engineering", lines[3])
        self.assertIn("https://doi.org/10.1145/3863960", lines[4])


class SupportingArtifactTests(unittest.TestCase):
    def test_verify_wrapper_uses_tested_scanner_not_live_cloud_guesses(self) -> None:
        text = (ROOT / "verify-remaining-resources.sh").read_text(encoding="utf-8")
        self.assertIn("scan_decommission.py", text)
        self.assertIn("decommission-inventory.json", text)
        self.assertNotIn("dig +short", text)
        self.assertNotIn("aws ec2", text)

    def test_shutdown_notices_require_evidence_and_rollback_context(self) -> None:
        for name in ("decommissioning-notification.txt", "decommissioning-notification.es.txt"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("[EVIDENCE_TICKET]", text)
            self.assertIn("[ROLLBACK_OWNER]", text)
            self.assertIn("[OBSERVATION_END]", text)
            self.assertNotIn("[T-90]", text)

    def test_post_audit_templates_keep_evidence_columns(self) -> None:
        expectations = {
            "post-decommissioning-audit.md": ("Owner", "Evidence", "Exit criterion"),
            "post-decommissioning-audit.es.md": ("Responsable", "Evidencia", "Criterio de salida"),
        }
        for name, columns in expectations.items():
            text = (ROOT / name).read_text(encoding="utf-8")
            for column in columns:
                self.assertIn(column, text)
            self.assertIn("residual", text.lower())


class AssetAndTemplateTests(unittest.TestCase):
    def test_templates_cover_all_checklist_blocks(self) -> None:
        for name in ("decommissioning-checklist.md", "decommissioning-checklist.es.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for block in ("0.", "1.", "2.", "3.", "4.", "5.", "6.", "7."):
                self.assertIn(f"## {block}", text)
            self.assertIn("Evidence", text) if name.endswith("checklist.md") else self.assertIn("Evidencia", text)

    def test_svgs_are_valid_xml(self) -> None:
        import xml.etree.ElementTree as ET

        paths = sorted((ROOT / "assets").glob("reversibility-*.svg"))
        paths += sorted((ROOT / "assets").glob("consumer-cadence-*.svg"))
        self.assertEqual(10, len(paths))
        for path in paths:
            root = ET.parse(path).getroot()
            self.assertTrue(root.tag.endswith("svg"))

    def test_consumer_cadence_svgs_regenerate_exactly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "generate_consumer_cadence_svg.py", "--out", tmp],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            for expected_path in sorted((ROOT / "assets").glob("consumer-cadence-*.svg")):
                generated_path = Path(tmp) / expected_path.name
                expected = expected_path.read_text(encoding="utf-8").replace("\r\n", "\n")
                generated = generated_path.read_text(encoding="utf-8").replace("\r\n", "\n")
                self.assertEqual(expected, generated, expected_path.name)

    def test_consumer_cadence_svgs_keep_fixture_counts_visible(self) -> None:
        en = (ROOT / "assets" / "consumer-cadence-en.svg").read_text(encoding="utf-8")
        es = (ROOT / "assets" / "consumer-cadence-es.svg").read_text(encoding="utf-8")
        for expected in ("3 requests", "5 requests", "4 requests", "1 request"):
            self.assertIn(expected, en)
        for expected in ("3 peticiones", "5 peticiones", "4 peticiones", "1 petición"):
            self.assertIn(expected, es)


if __name__ == "__main__":
    unittest.main()
