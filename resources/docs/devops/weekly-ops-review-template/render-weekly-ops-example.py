#!/usr/bin/env python3
"""Render the filled weekly ops review example from the JSON fixture."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any


def cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "---|" * len(headers),
    ]
    lines.extend("| " + " | ".join(cell(value) for value in row) + " |" for row in rows)
    return "\n".join(lines)


def load_summarizer() -> Any:
    script = Path(__file__).with_name("summarize-week.py")
    spec = importlib.util.spec_from_file_location("summarize_week", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def render(data: dict[str, Any]) -> str:
    meta = data["meta"]
    summarizer = load_summarizer()
    summary = summarizer.render_summary(data).strip().replace("## Week at a glance", "## 2. Week at a glance", 1)

    parts: list[str] = [
        f"# Weekly Ops Review: {data['week_start']} to {data['week_end']}",
        "",
        "> Synthetic worked example generated from `week.example.json`; names and services are fictional, but the calculations and validation chain are real.",
        "",
        f"**Facilitator:** {meta['facilitator']}",
        f"**Attendees:** {'; '.join(meta['attendees'])}",
        f"**Data sources:** {', '.join(meta['data_sources'])}",
        "",
        "## 1. Previous action items",
        "",
        table(
            ["ID", "Action", "Owner", "Due", "Status", "Evidence or decision"],
            [
                [item["id"], item["action"], item["owner"], item["due"], item["status"], item["evidence"]]
                for item in data["previous_action_items"]
            ],
        ),
        "",
        summary,
        "",
        data["narrative"],
        "",
        "## 3. Incidents and themes",
        "",
        table(
            ["ID", "Severity", "Service", "Root cause", "MTTD", "MTTR", "Customer impact", "Follow-up", "Owner", "Status"],
            [
                [
                    item["id"],
                    item["severity"],
                    item["service"],
                    item["root_cause"],
                    f"{item['detect_min']} min",
                    f"{item['resolve_min']} min",
                    item["customer_impact"],
                    item["follow_up"],
                    item["owner"],
                    item["status"],
                ]
                for item in data["incidents"]
            ],
        ),
        "",
        "### Themes that need action",
        "",
        table(
            ["Theme", "Occurrences", "Services", "Why it matters", "Action"],
            [
                [item["theme"], item["occurrences"], item["services"], item["why_it_matters"], item["action"]]
                for item in data["themes"]
            ],
        ),
        "",
        "## 4. Paging and alert quality",
        "",
        table(
            ["Alert", "Service", "Pages", "Actionable?", "What happened", "Decision"],
            [
                [item["alert"], item["service"], item["pages"], item["actionable"], item["what_happened"], item["decision"]]
                for item in data["paging_events"]
            ],
        ),
        "",
        "### Non-paging signals worth acting on",
        "",
        table(
            ["Signal", "Service", "Why it matters", "Action"],
            [
                [item["signal"], item["service"], item["why_it_matters"], item["action"]]
                for item in data["non_paging_signals"]
            ],
        ),
        "",
        "## 5. Monitoring changes and silences",
        "",
        table(
            ["Change", "Alert/service", "Owner", "Reason", "Review date"],
            [
                [item["change"], item["alert_or_service"], item["owner"], item["reason"], item["review_date"]]
                for item in data["monitoring_changes"]
            ],
        ),
        "",
        "## 6. Planned production changes",
        "",
        table(
            ["Change", "Service/window", "Risk", "Rollback or mitigation", "Owner"],
            [
                [item["change"], item["service_window"], item["risk"], item["rollback_or_mitigation"], item["owner"]]
                for item in data["planned_changes"]
            ],
        ),
        "",
        "## 7. Service health and error budgets",
        "",
        table(
            ["Service", "SLO", "Actual", "Error budget left", "Saturation", "Trend", "Decision"],
            [
                [item["service"], item["slo"], item["actual"], item["error_budget_left"], item["saturation"], item["trend"], item["decision"]]
                for item in data["services"]
            ],
        ),
        "",
        "## 8. Cloud cost",
        "",
        table(
            ["Category", "This week", "Last week", "Delta", "Budget", "Notes"],
            [
                [
                    item["category"],
                    f"${item['this_week']:,}".replace(",", " "),
                    f"${item['last_week']:,}".replace(",", " "),
                    f"{((item['this_week'] - item['last_week']) / item['last_week'] * 100):+.0f}%",
                    f"${item['budget']:,}".replace(",", " "),
                    item["notes"],
                ]
                for item in data["cost_categories"]
            ],
        ),
        "",
        "### Efficiency measure",
        "",
        table(
            ["Measure", "This week", "Last week", "Target", "Notes"],
            [
                [
                    data["cost_efficiency"]["measure"],
                    f"${data['cost_efficiency']['this_week']:.2f}",
                    f"${data['cost_efficiency']['last_week']:.2f}",
                    data["cost_efficiency"]["target"],
                    data["cost_efficiency"]["notes"],
                ]
            ],
        ) if data.get("cost_efficiency") else "",
        "",
        "### Cost drivers and actions",
        "",
        table(
            ["Driver", "Evidence", "Action", "Owner", "Due"],
            [
                [item["driver"], item["evidence"], item["action"], item["owner"], item["due"]]
                for item in data["cost_drivers"]
            ],
        ),
        "",
        "## 9. Risks and escalations",
        "",
        table(
            ["Risk", "Signal", "Impact", "Mitigation", "Owner", "Escalation"],
            [
                [item["risk"], item["signal"], item["impact"], item["mitigation"], item["owner"], item["escalation"]]
                for item in data["risks"]
            ],
        ),
        "",
        "## 10. New action items",
        "",
        table(
            ["Priority", "Action", "Owner", "Due", "Done means"],
            [
                [item["priority"], item["action"], item["owner"], item["due"], item["done_means"]]
                for item in data["new_action_items"]
            ],
        ),
        "",
    ]
    return "\n".join(parts)


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print("Usage: python render-weekly-ops-example.py week.example.json [output.md]", file=sys.stderr)
        return 2
    source = Path(sys.argv[1])
    output = Path(sys.argv[2]) if len(sys.argv) == 3 else None
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read week JSON: {exc}", file=sys.stderr)
        return 2
    rendered = render(data)
    if output is None:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(rendered, end="")
    else:
        output.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
