#!/usr/bin/env python3
"""Validate that a filled weekly ops review has the minimum operational evidence."""

from __future__ import annotations

import re
import sys
from pathlib import Path

SECTION_SETS = {
    "en": [
        "## 1. Previous action items",
        "## 2. Week at a glance",
        "## 3. Incidents and themes",
        "## 4. Paging and alert quality",
        "## 5. Monitoring changes and silences",
        "## 6. Planned production changes",
        "## 7. Service health and error budgets",
        "## 8. Cloud cost",
        "## 9. Risks and escalations",
        "## 10. New action items",
    ],
    "es": [
        "## 1. Acciones pendientes de la semana anterior",
        "## 2. Semana de un vistazo",
        "## 3. Incidentes y patrones",
        "## 4. Paging y calidad de alertas",
        "## 5. Cambios de monitorización y silencios",
        "## 6. Cambios de producción planificados",
        "## 7. Salud de servicios y error budgets",
        "## 8. Coste cloud",
        "## 9. Riesgos y escalado",
        "## 10. Nuevas acciones",
    ],
}

METRIC_ROWS_BY_LANG = {
    "en": [
        "Incidents",
        "SEV-1/SEV-2 incidents",
        "Mean time to detect",
        "Mean time to resolve",
        "Paging alerts",
        "Off-hours pages",
        "Unactionable paging alerts",
        "Cloud cost",
        "Error budget remaining",
    ],
    "es": [
        "Incidentes",
        "Incidentes SEV-1/SEV-2",
        "Tiempo medio de detección",
        "Tiempo medio de resolución",
        "Alertas con paging",
        "Pages fuera de horario",
        "Alertas con paging no accionables",
        "Coste cloud",
        "Error budget restante",
    ],
}

TITLE_RES = {
    "en": re.compile(r"^# Weekly Ops Review: \d{4}-\d{2}-\d{2} to \d{4}-\d{2}-\d{2}\s*$", re.MULTILINE),
    "es": re.compile(r"^# Revisión operativa semanal: \d{4}-\d{2}-\d{2} a \d{4}-\d{2}-\d{2}\s*$", re.MULTILINE),
}

PLACEHOLDER_RE = re.compile(r"(?<!!)\[[^\]\n]{1,100}\](?!\()|<[^<>\n]{1,100}>")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
OWNER_RE = re.compile(r"^@[A-Za-z0-9_-]+$")


def lines_in_section(text: str, heading: str) -> list[str]:
    lines = text.splitlines()
    try:
        start = lines.index(heading)
    except ValueError:
        return []
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("## "):
            end = index
            break
    return lines[start + 1 : end]


def table_rows(lines: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if cells and all(set(cell) <= {"-", ":", " "} for cell in cells):
            continue
        rows.append(cells)
    if rows:
        rows = rows[1:]
    return rows


def detect_language(text: str) -> str:
    if "# Revisión operativa semanal:" in text or "## 1. Acciones pendientes de la semana anterior" in text:
        return "es"
    return "en"


def validate(text: str) -> tuple[list[str], dict[str, int]]:
    errors: list[str] = []
    stats = {"sections": 0, "action_items": 0}

    language = detect_language(text)
    required_sections = SECTION_SETS[language]
    metric_rows = METRIC_ROWS_BY_LANG[language]
    stats["total_sections"] = len(SECTION_SETS[language])

    if not TITLE_RES[language].search(text):
        expected = "YYYY-MM-DD to YYYY-MM-DD" if language == "en" else "YYYY-MM-DD a YYYY-MM-DD"
        errors.append(f"missing or invalid title dates: use the template title with {expected}")

    for heading in required_sections:
        if heading in text:
            stats["sections"] += 1
        else:
            errors.append(f"missing section: {heading}")

    placeholder_hits = PLACEHOLDER_RE.findall(text)
    if placeholder_hits:
        sample = ", ".join(sorted(set(placeholder_hits))[:5])
        errors.append(f"unreplaced placeholders remain: {sample}")

    glance_rows = table_rows(lines_in_section(text, required_sections[1]))
    metric_names = {row[0] for row in glance_rows if row}
    for metric in metric_rows:
        if metric not in metric_names:
            errors.append(f"missing metric row in Week at a glance: {metric}")

    previous_rows = table_rows(lines_in_section(text, required_sections[0]))
    for row in previous_rows:
        if len(row) < 6:
            errors.append("previous action item row has fewer than 6 cells")
            continue
        if not row[5] or row[5] in {"-", "TBD"}:
            errors.append(f"previous action {row[0]} has no evidence or decision")

    incident_lines = lines_in_section(text, required_sections[2])
    if "No incidents" not in text and "No hubo incidentes" not in text and not table_rows(incident_lines):
        errors.append("incident table is empty; write 'No incidents this week' explicitly if applicable")

    cost_rows = table_rows(lines_in_section(text, required_sections[7]))
    if not cost_rows:
        errors.append("cloud cost section has no cost rows")

    action_rows = table_rows(lines_in_section(text, required_sections[9]))
    stats["action_items"] = len(action_rows)
    if not action_rows and "No new action items" not in text and "No hay nuevas acciones" not in text:
        errors.append("new action item table is empty; write 'No new action items' explicitly if applicable")
    for row in action_rows:
        if len(row) < 5:
            errors.append("new action item row has fewer than 5 cells")
            continue
        priority, action, owner, due, done_means = row[:5]
        if priority not in {"P1", "P2", "P3"}:
            errors.append(f"invalid action priority '{priority}': use P1, P2, or P3")
        if len(action) < 15:
            errors.append("new action item is too vague; make the action specific")
        if not OWNER_RE.match(owner):
            errors.append(f"action owner '{owner}' is invalid; use one accountable handle such as @alice")
        if not ISO_DATE_RE.match(due):
            errors.append(f"action due date '{due}' is invalid; use YYYY-MM-DD")
        if len(done_means) < 12:
            errors.append(f"action '{action[:40]}' lacks a verifiable completion condition")

    if "Error budget remaining" in text and "error budget" not in text.lower():
        errors.append("error budget metric exists but the review never discusses the budget consequence")

    return errors, stats


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python validate-weekly-ops-review.py weekly-ops-review.md", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
        return 2

    errors, stats = validate(text)
    if errors:
        print(f"FAIL {path}")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"PASS {path}")
    print(f"required sections present: {stats['sections']}/{stats['total_sections']}")
    print(f"new action items valid: {stats['action_items']}/{stats['action_items']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
