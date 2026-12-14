#!/usr/bin/env python3
"""Summarize weekly operations metrics from a small JSON export."""

import json
import sys
from typing import Any

HIGH_SEVERITIES = {"SEV-1", "SEV-2", "SEV1", "SEV2", "P0", "P1"}


def num(value: Any, default: float = 0.0) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def trend(current: float, previous: float) -> str:
    if current > previous:
        return "↑"
    if current < previous:
        return "↓"
    return "→"


def fmt_minutes(value: float) -> str:
    return f"{value:.0f} min"


def fmt_money(value: float) -> str:
    return f"${value:,.0f}".replace(",", " ")


def fmt_pct(value: float) -> str:
    return f"{value:.0f}%"


def pct_change(current: float, previous: float) -> float:
    return ((current - previous) / previous * 100.0) if previous else 0.0


def severity_key(value: Any) -> str:
    return str(value or "").strip().upper()


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    incidents = data.get("incidents", [])
    if not isinstance(incidents, list):
        incidents = []

    previous = data.get("previous_week", {}) if isinstance(data.get("previous_week"), dict) else {}
    paging = data.get("paging_alerts", {}) if isinstance(data.get("paging_alerts"), dict) else {}
    cloud_cost = data.get("cloud_cost", {}) if isinstance(data.get("cloud_cost"), dict) else {}
    error_budget = data.get("error_budget", {}) if isinstance(data.get("error_budget"), dict) else {}
    targets = data.get("targets", {}) if isinstance(data.get("targets"), dict) else {}

    detect_times = [num(item.get("detect_min")) for item in incidents if isinstance(item, dict)]
    resolve_times = [num(item.get("resolve_min")) for item in incidents if isinstance(item, dict)]
    high_count = sum(
        1
        for item in incidents
        if isinstance(item, dict) and severity_key(item.get("severity")) in HIGH_SEVERITIES
    )

    cost_now = num(cloud_cost.get("this_week"), num(data.get("cost_this_week")))
    cost_previous = num(previous.get("cloud_cost"), num(data.get("cost_last_week")))
    budget_now = num(error_budget.get("this_week_pct"), num(data.get("error_budget_pct")))
    budget_previous = num(previous.get("error_budget_pct"), num(data.get("error_budget_last_pct")))

    page_count = num(paging.get("total"), num(data.get("paging_alerts")))
    noisy_count = num(paging.get("unactionable"), num(data.get("unactionable_paging_alerts")))
    previous_pages = num(previous.get("paging_alerts"))
    previous_noisy = num(previous.get("unactionable_paging_alerts"))
    off_hours = num(paging.get("off_hours"))
    previous_off_hours = num(previous.get("off_hours_pages"))

    unactionable_pct = noisy_count / page_count * 100.0 if page_count else 0.0
    previous_unactionable_pct = previous_noisy / previous_pages * 100.0 if previous_pages else 0.0

    return {
        "incident_count": len(incidents),
        "previous_incident_count": num(previous.get("incident_count")),
        "high_count": high_count,
        "previous_high_count": num(previous.get("sev_1_2_count")),
        "mttd": mean(detect_times),
        "previous_mttd": num(previous.get("mttd_min")),
        "mttr": mean(resolve_times),
        "previous_mttr": num(previous.get("mttr_min")),
        "page_count": page_count,
        "previous_page_count": previous_pages,
        "off_hours": off_hours,
        "previous_off_hours": previous_off_hours,
        "unactionable_pct": unactionable_pct,
        "previous_unactionable_pct": previous_unactionable_pct,
        "cost_now": cost_now,
        "cost_previous": cost_previous,
        "cost_budget": num(cloud_cost.get("budget"), num(data.get("cost_budget"))),
        "budget_now": budget_now,
        "budget_previous": budget_previous,
        "budget_target": num(error_budget.get("target_min_pct"), 50.0),
        "targets": targets,
    }


def target_text(targets: dict[str, Any], key: str, default: str) -> str:
    value = targets.get(key, default)
    return str(value)


def render_summary(data: dict[str, Any]) -> str:
    s = summarize(data)
    targets = s["targets"]
    rows = [
        (
            "Incidents",
            str(s["incident_count"]),
            str(int(s["previous_incident_count"])),
            trend(s["incident_count"], s["previous_incident_count"]),
            target_text(targets, "incident_max", "≤ 2"),
        ),
        (
            "SEV-1/SEV-2 incidents",
            str(s["high_count"]),
            str(int(s["previous_high_count"])),
            trend(s["high_count"], s["previous_high_count"]),
            target_text(targets, "sev_1_2_max", "0"),
        ),
        (
            "Mean time to detect",
            fmt_minutes(s["mttd"]),
            fmt_minutes(s["previous_mttd"]),
            trend(s["mttd"], s["previous_mttd"]),
            target_text(targets, "mttd_max", "≤ 5 min"),
        ),
        (
            "Mean time to resolve",
            fmt_minutes(s["mttr"]),
            fmt_minutes(s["previous_mttr"]),
            trend(s["mttr"], s["previous_mttr"]),
            target_text(targets, "mttr_max", "≤ 30 min"),
        ),
        (
            "Paging alerts",
            f"{s['page_count']:.0f}",
            f"{s['previous_page_count']:.0f}",
            trend(s["page_count"], s["previous_page_count"]),
            target_text(targets, "paging_alerts_max", "≤ 7"),
        ),
        (
            "Off-hours pages",
            f"{s['off_hours']:.0f}",
            f"{s['previous_off_hours']:.0f}",
            trend(s["off_hours"], s["previous_off_hours"]),
            target_text(targets, "off_hours_pages_max", "≤ 2"),
        ),
        (
            "Unactionable paging alerts",
            fmt_pct(s["unactionable_pct"]),
            fmt_pct(s["previous_unactionable_pct"]),
            trend(s["unactionable_pct"], s["previous_unactionable_pct"]),
            target_text(targets, "unactionable_page_max_pct", "< 20%"),
        ),
        (
            "Cloud cost",
            fmt_money(s["cost_now"]),
            fmt_money(s["cost_previous"]),
            trend(s["cost_now"], s["cost_previous"]),
            target_text(targets, "cloud_cost_budget", f"≤ {fmt_money(s['cost_budget'])}"),
        ),
        (
            "Error budget remaining",
            fmt_pct(s["budget_now"]),
            fmt_pct(s["budget_previous"]),
            trend(s["budget_now"], s["budget_previous"]),
            target_text(targets, "error_budget_min", f"> {fmt_pct(s['budget_target'])}"),
        ),
    ]

    lines = [
        "## Week at a glance",
        "",
        "| Metric | This week | Last week | Trend | Target |",
        "|---|---:|---:|:---:|---|",
    ]
    lines.extend(f"| {label} | {now} | {before} | {direction} | {target} |" for label, now, before, direction, target in rows)

    warnings: list[str] = []
    cost_delta = pct_change(s["cost_now"], s["cost_previous"])
    if cost_delta > 5.0:
        warnings.append(
            f"- Cloud cost increased {cost_delta:.1f}% week over week; identify the driver and owner before the meeting ends."
        )
    if s["budget_now"] < s["budget_target"]:
        warnings.append(
            f"- Error budget remaining ({fmt_pct(s['budget_now'])}) is below the agreed floor ({fmt_pct(s['budget_target'])}); review release risk explicitly."
        )
    max_noise = targets.get("unactionable_page_max_pct")
    max_noise_pct = num(str(max_noise).replace("<", "").replace("%", "").strip(), 20.0) if max_noise else 20.0
    if s["unactionable_pct"] > max_noise_pct:
        warnings.append(
            f"- Unactionable paging alerts are {fmt_pct(s['unactionable_pct'])}; tune, silence with expiry, or remove the noisy alert."
        )

    if warnings:
        lines.extend(["", "### Warnings"])
        lines.extend(warnings)
    return "\n".join(lines) + "\n"


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python summarize-week.py week.json", file=sys.stderr)
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        with open(sys.argv[1], encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read week JSON: {exc}", file=sys.stderr)
        return 2
    print(render_summary(data), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
