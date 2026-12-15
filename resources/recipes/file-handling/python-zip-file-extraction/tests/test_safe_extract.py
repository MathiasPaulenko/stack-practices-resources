import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from safe_extract import run_manifest, safe_extract


FIXTURES = Path(__file__).parents[1] / "fixtures"
RESOURCE_ROOT = Path(__file__).parents[1]
EXAMPLE = RESOURCE_ROOT / "examples" / "basic_usage.py"


class SafeExtractTests(unittest.TestCase):
    def test_manifest_decisions_match(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            results = run_manifest(
                FIXTURES / "manifest.json",
                Path(temp_dir) / "results.json",
            )
        self.assertTrue(all(item["decision"] == item["expected"] for item in results))

    def test_two_dots_inside_filename_are_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "output"
            report = safe_extract(FIXTURES / "dotted-name.zip", destination)
            self.assertEqual(report.decision, "accepted")
            self.assertEqual((destination / "report..txt").read_bytes(), b"valid")

    def test_rejected_archive_leaves_no_destination(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "output"
            report = safe_extract(FIXTURES / "traversal.zip", destination)
            self.assertEqual(report.decision, "rejected")
            self.assertFalse(destination.exists())

    def test_path_components_are_checked_not_substrings(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            archive_path = Path(temp_dir) / "names.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("safe..name.txt", b"ok")
                archive.writestr("folder/../escape.txt", b"bad")
            report = safe_extract(archive_path, Path(temp_dir) / "output")
            self.assertEqual(report.decision, "rejected")

    def test_versioned_basic_example_extracts_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            shutil.copy2(FIXTURES / "basic.zip", workspace / "upload.zip")
            environment = os.environ.copy()
            environment["PYTHONPATH"] = str(RESOURCE_ROOT)
            result = subprocess.run(
                [sys.executable, str(EXAMPLE)],
                cwd=workspace,
                env=environment,
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "Extracted 1 files")


if __name__ == "__main__":
    unittest.main()
