"""The copyable control-plane example must stay synchronized with the toolkit."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "control-plane"


def test_example_workflow_contains_the_documented_control_jobs() -> None:
    workflow = (EXAMPLE / ".github" / "workflows" / "docs-control.yml").read_text(encoding="utf-8")

    assert "actions/checkout@v4" in workflow
    assert "actions/setup-python@v5" in workflow
    assert "markdownlint-cli2@0.24.2" in workflow
    assert "markdown-link-check@3.15.0" in workflow
    assert "vale_3.29.0_Linux_64-bit.tar.gz" in workflow
    assert "docs-not-needed" in workflow
    assert "tools/docs/docs_pr_guard.py" in workflow
    assert "tools/docs/docs_drift_audit.py" in workflow
    assert "GITHUB_STEP_SUMMARY" in workflow
    assert (EXAMPLE / ".markdownlint-cli2.jsonc").exists()


def test_example_toolkit_files_are_byte_identical_to_canonical_versions() -> None:
    for name in ["docs_drift_audit.py", "docs_pr_guard.py"]:
        assert (EXAMPLE / "tools" / "docs" / name).read_bytes() == (ROOT / name).read_bytes()


def test_example_codeowners_assigns_documentation_paths() -> None:
    codeowners = (EXAMPLE / ".github" / "CODEOWNERS").read_text(encoding="utf-8")

    assert "/README.md" in codeowners
    assert "/docs/runbook.md" in codeowners
    assert "/docs/adr/" in codeowners
    assert "@service-team" in codeowners
    assert "@oncall" in codeowners
