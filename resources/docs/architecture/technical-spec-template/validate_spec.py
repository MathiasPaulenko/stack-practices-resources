#!/usr/bin/env python3
"""Validate a technical specification written with the companion template."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path


VALID_STATUSES = {"draft", "in-review", "approved", "implemented", "rejected", "superseded"}

STATUS_ALIASES = {
    "draft": "draft",
    "borrador": "draft",
    "in-review": "in-review",
    "in review": "in-review",
    "en-revision": "in-review",
    "en revision": "in-review",
    "approved": "approved",
    "aprobada": "approved",
    "aprobado": "approved",
    "implemented": "implemented",
    "implementada": "implemented",
    "implementado": "implemented",
    "rejected": "rejected",
    "rechazada": "rejected",
    "rechazado": "rejected",
    "superseded": "superseded",
    "reemplazada": "superseded",
    "reemplazado": "superseded",
}

SECTION_ALIASES = {
    "context and scope": "context and scope",
    "contexto y alcance": "context and scope",
    "goals and non-goals": "goals and non-goals",
    "objetivos y no objetivos": "goals and non-goals",
    "requirements": "requirements",
    "requisitos": "requirements",
    "proposed design": "proposed design",
    "diseno propuesto": "proposed design",
    "decision ledger": "decision ledger",
    "registro de decisiones": "decision ledger",
    "cross-cutting concerns": "cross-cutting concerns",
    "preocupaciones transversales": "cross-cutting concerns",
    "rollout, migration, and rollback": "rollout, migration, and rollback",
    "rollout, migracion y rollback": "rollout, migration, and rollback",
    "testing and acceptance": "testing and acceptance",
    "pruebas y aceptacion": "testing and acceptance",
    "risks and open questions": "risks and open questions",
    "riesgos y preguntas abiertas": "risks and open questions",
    "change log": "change log",
    "registro de cambios": "change log",
}

REQUIRED_SECTIONS = {
    "context and scope": "Context and Scope",
    "goals and non-goals": "Goals and Non-Goals",
    "requirements": "Requirements",
    "proposed design": "Proposed Design",
    "decision ledger": "Decision Ledger",
    "cross-cutting concerns": "Cross-Cutting Concerns",
    "rollout, migration, and rollback": "Rollout, Migration, and Rollback",
    "testing and acceptance": "Testing and Acceptance",
    "risks and open questions": "Risks and Open Questions",
    "change log": "Change Log",
}

METADATA_ALIASES = {
    "Status": ("Status", "Estado"),
    "Owner": ("Owner", "Responsable", "Dueño"),
    "Reviewers": ("Reviewers", "Revisores"),
    "Approval date": ("Approval date", "Fecha de aprobación"),
}


@dataclass(frozen=True)
class Finding:
    severity: str
    rule: str
    message: str
    line: int | None = None

    def as_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "severity": self.severity,
            "rule": self.rule,
            "message": self.message,
        }
        if self.line is not None:
            data["line"] = self.line
        return data


@dataclass(frozen=True)
class ValidationResult:
    source: str
    findings: list[Finding]

    @property
    def errors(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [finding for finding in self.findings if finding.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str, object]:
        return {
            "file": self.source,
            "status": "pass" if self.ok else "fail",
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "findings": [finding.as_dict() for finding in self.findings],
        }


def strip_fenced_code(text: str) -> str:
    lines: list[str] = []
    in_code = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            lines.append(line)
    return "\n".join(lines)


def canonical_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.strip().lower())
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", without_accents)


def normalize_heading(heading: str) -> str:
    heading = re.sub(r"^\d+\.\s*", "", heading.strip())
    canonical = canonical_text(heading)
    return SECTION_ALIASES.get(canonical, canonical)


def split_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            current = normalize_heading(match.group(1))
            sections[current] = []
            continue
        if current is not None:
            sections[current].append(line)
    return {name: "\n".join(lines).strip() for name, lines in sections.items()}


def markdown_table_rows(section: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows


def metadata_value(text: str, field: str) -> str | None:
    for alias in METADATA_ALIASES.get(field, (field,)):
        pattern = rf"^\|\s*{re.escape(alias)}\s*\|\s*(.*?)\s*\|\s*$"
        match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip()
    return None


def canonical_status(value: str) -> str:
    return STATUS_ALIASES.get(canonical_text(value), canonical_text(value))


def is_iso_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def requirement_rows(requirements_section: str) -> list[list[str]]:
    return [
        row
        for row in markdown_table_rows(requirements_section)
        if row and re.fullmatch(r"(?:FR|NFR)-\d+", row[0])
    ]


def subsection(section: str, *headings: str) -> str:
    wanted = {canonical_text(heading) for heading in headings}
    capturing = False
    collected: list[str] = []
    for line in section.splitlines():
        match = re.match(r"^###\s+(.+?)\s*$", line)
        if match:
            current = canonical_text(match.group(1))
            if capturing:
                break
            capturing = current in wanted
            continue
        if capturing:
            collected.append(line)
    return "\n".join(collected).strip()


def validate_markdown(text: str, source: str = "<stdin>") -> ValidationResult:
    findings: list[Finding] = []
    plain = strip_fenced_code(text)
    sections = split_sections(plain)

    for normalized, display in REQUIRED_SECTIONS.items():
        if normalized not in sections:
            findings.append(
                Finding("error", "missing-section", f"Missing required section: {display}.")
            )

    for line_number, line in enumerate(plain.splitlines(), start=1):
        if re.search(r"\b(?:TBD|TODO|FIXME|XXX|POR DEFINIR)\b", line, flags=re.IGNORECASE) or re.search(
            r"<[A-Za-z][^>\n]{1,60}>", line
        ):
            findings.append(
                Finding(
                    "error",
                    "placeholder-text",
                    "Replace template placeholders before review.",
                    line_number,
                )
            )

    status_value = metadata_value(plain, "Status")
    status = canonical_status(status_value) if status_value else None
    if not status_value:
        findings.append(Finding("error", "missing-status", "The metadata table needs a Status field."))
    elif status not in VALID_STATUSES:
        findings.append(
            Finding("error", "invalid-status", f"Status must be one of: {', '.join(sorted(VALID_STATUSES))}.")
        )

    for field in ("Owner", "Reviewers"):
        value = metadata_value(plain, field)
        if not value or value in {"-", "—"}:
            findings.append(Finding("error", f"missing-{field.lower()}", f"The metadata table needs {field}."))

    approval_date = metadata_value(plain, "Approval date")
    if status in {"approved", "implemented"}:
        if not approval_date or not is_iso_date(approval_date):
            findings.append(
                Finding(
                    "error",
                    "missing-approval-date",
                    "Approved or implemented specs need an ISO approval date (YYYY-MM-DD).",
                )
            )

    requirements = sections.get("requirements", "")
    req_rows = requirement_rows(requirements)
    requirement_ids = [row[0] for row in req_rows]
    duplicates = sorted({req_id for req_id in requirement_ids if requirement_ids.count(req_id) > 1})
    for req_id in duplicates:
        findings.append(
            Finding("error", "duplicate-requirement-id", f"Requirement ID {req_id} is defined more than once.")
        )

    if not any(req_id.startswith("FR-") for req_id in requirement_ids):
        findings.append(Finding("error", "missing-functional-requirement", "Define at least one FR-n requirement."))
    if not any(req_id.startswith("NFR-") for req_id in requirement_ids):
        findings.append(Finding("error", "missing-nonfunctional-requirement", "Define at least one NFR-n requirement."))

    for row in req_rows:
        if row[0].startswith("NFR-"):
            target = row[2] if len(row) > 2 else ""
            verification = row[3] if len(row) > 3 else ""
            if not re.search(r"\d", target) or not verification:
                findings.append(
                    Finding(
                        "error",
                        "unmeasurable-nfr",
                        f"{row[0]} needs a numeric target and a verification method.",
                    )
                )

    testing = sections.get("testing and acceptance", "")
    for req_id in sorted(set(requirement_ids)):
        if not re.search(rf"\b{re.escape(req_id)}\b", testing):
            findings.append(
                Finding(
                    "error",
                    "untraced-requirement",
                    f"{req_id} is not traced to a test or acceptance check.",
                )
            )

    decision_ledger = sections.get("decision ledger", "")
    decision_rows = markdown_table_rows(decision_ledger)
    alternative_rows = [row for row in decision_rows if row and re.fullmatch(r"ALT-\d+", row[0])]
    rejection_phrases = ("rejected because", "rechazada porque", "rechazado porque")
    if not alternative_rows:
        findings.append(
            Finding("error", "missing-alternative", "Document at least one ALT-n option in the decision ledger.")
        )
    elif not any(phrase in " ".join(row).lower() for row in alternative_rows for phrase in rejection_phrases):
        findings.append(
            Finding(
                "error",
                "weak-alternative-rationale",
                "At least one rejected alternative needs an explicit 'rejected because' reason.",
            )
        )

    cross_cutting = canonical_text(sections.get("cross-cutting concerns", ""))
    concerns = [
        keyword
        for keyword in (
            "security",
            "seguridad",
            "privacy",
            "privacidad",
            "observability",
            "observabilidad",
            "monitoring",
            "performance",
            "rendimiento",
            "cost",
            "coste",
            "scalability",
            "escalabilidad",
        )
        if keyword in cross_cutting
    ]
    if "cross-cutting concerns" in sections and len(concerns) < 2:
        findings.append(
            Finding(
                "error",
                "thin-cross-cutting",
                "Cross-cutting concerns should cover at least two operational dimensions or say why they do not apply.",
            )
        )

    rollout = sections.get("rollout, migration, and rollback", "")
    rollback = subsection(rollout, "Rollback")
    rollback_lower = canonical_text(rollback)
    has_trigger = any(
        word in rollback_lower
        for word in ("trigger", "disparador", "if ", "si ", "when ", "cuando", "threshold", "umbral", "error rate", "tasa de error")
    )
    has_action = any(
        word in rollback_lower
        for word in (
            "disable",
            "deshabilitar",
            "revert",
            "revertir",
            "restore",
            "restaurar",
            "rollback",
            "roll back",
            "downgrade",
            "volver",
        )
    )
    if len(rollback) < 80 or not has_trigger or not has_action:
        findings.append(
            Finding(
                "error",
                "weak-rollback-plan",
                "Rollback needs a concrete trigger and the action that restores the previous behavior.",
            )
        )

    risks_questions = sections.get("risks and open questions", "")
    risks = subsection(risks_questions, "Risks", "Riesgos")
    risk_rows = [row for row in markdown_table_rows(risks) if row and row[0].lower() not in {"risk", "riesgo"}]
    if risk_rows == [] and not any(word in canonical_text(risks) for word in ("none", "ninguno", "ninguna")):
        findings.append(Finding("error", "missing-risk-assessment", "Document at least one risk or explicitly write None."))

    open_questions = subsection(risks_questions, "Open Questions", "Preguntas Abiertas")
    for row in markdown_table_rows(open_questions):
        if not row or not re.fullmatch(r"OQ-\d+", row[0]):
            continue
        owner = row[2] if len(row) > 2 else ""
        due = row[3] if len(row) > 3 else ""
        if not owner or not is_iso_date(due):
            findings.append(
                Finding(
                    "error",
                    "malformed-open-question",
                    f"{row[0]} needs an owner and an ISO due date (YYYY-MM-DD).",
                )
            )

    change_log = sections.get("change log", "")
    change_rows = markdown_table_rows(change_log)
    change_entries = [row for row in change_rows if row and re.search(r"\d{4}-\d{2}-\d{2}", " ".join(row))]
    if status in {"approved", "implemented"} and not change_entries:
        findings.append(
            Finding(
                "error",
                "missing-change-log-entry",
                "Approved or implemented specs need at least one dated change-log entry.",
            )
        )

    return ValidationResult(source=source, findings=findings)


def format_text_report(result: ValidationResult) -> str:
    status = "PASS" if result.ok else "FAIL"
    lines = [f"{status} {result.source} — {len(result.errors)} errors, {len(result.warnings)} warnings"]
    for finding in result.findings:
        location = f":{finding.line}" if finding.line is not None else ""
        lines.append(f"{finding.severity.upper()} [{finding.rule}]{location} {finding.message}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a technical specification markdown file.")
    parser.add_argument("spec", type=Path, help="Path to the markdown spec")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args(argv)

    text = args.spec.read_text(encoding="utf-8")
    result = validate_markdown(text, source=str(args.spec))
    if args.json:
        print(json.dumps(result.as_dict(), indent=2, ensure_ascii=False))
    else:
        print(format_text_report(result))
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
