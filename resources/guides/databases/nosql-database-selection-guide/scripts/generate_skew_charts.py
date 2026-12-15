#!/usr/bin/env python3
"""Generate the tenant-skew dataset and SVG charts for the NoSQL selection guide.

The fixture is rebuilt with the exact function the probe harness uses, so the dataset
and the charts come from the same deterministic distribution as the recorded run.
The script refuses to write anything if the regenerated distribution does not match
the canonical access-probes.json — that guard is what keeps the surfaces synchronized.
"""

import importlib.util
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

spec = importlib.util.spec_from_file_location("probes", ROOT / "bakeoff" / "run_access_probes.py")
probes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probes)


def esc(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt_int(value, lang):
    return f"{value:,}" if lang == "en" else f"{value:,}".replace(",", ".")


def build_dataset():
    canonical = json.loads((RESULTS / "access-probes.json").read_text(encoding="utf-8"))
    cfg = canonical["configuration"]
    fixture_config = {
        "seed": canonical["seed"],
        "tenants": cfg["tenants"],
        "events": cfg["seeded_events"],
        "zipf_s": cfg["zipf_exponent"],
        "payload_bytes": cfg["payload_bytes"],
    }
    fixture = probes.build_fixture(fixture_config)
    counts = fixture["counts"]
    ranked = sorted(((tenant, counts.get(tenant, 0)) for tenant in fixture["tenants"]), key=lambda row: -row[1])

    top_n = max(1, round(cfg["tenants"] * 0.01))
    top_share = sum(count for _, count in ranked[:top_n]) / cfg["seeded_events"]

    expected = canonical["distribution"]
    assert fixture["distribution"]["hottest_tenant"] == expected["hottest_tenant"], "hottest tenant diverged from canonical run"
    assert fixture["distribution"]["hottest_tenant_events"] == expected["hottest_tenant_events"], "hottest tenant count diverged"
    assert round(top_share, 4) == expected["top_1_percent_tenant_share"], "top-1% share diverged"

    nonzero = [count for _, count in ranked if count > 0]
    return {
        "seed": canonical["seed"],
        "tenants": cfg["tenants"],
        "seeded_events": cfg["seeded_events"],
        "zipf_exponent": cfg["zipf_exponent"],
        "hottest_tenant": ranked[0][0],
        "hottest_tenant_events": ranked[0][1],
        "top_1_percent_tenant_count": top_n,
        "top_1_percent_tenant_share": round(top_share, 4),
        "median_tenant_events": statistics.median(nonzero),
        "tenants_with_zero_events": sum(1 for _, count in ranked if count == 0),
        "ranked_counts": [count for _, count in ranked],
        "source": "rebuilt with build_fixture() from bakeoff/run_access_probes.py using the canonical seed",
    }, ranked


def skew_chart(data, ranked, mobile=False, lang="en"):
    width, height = (360, 520) if mobile else (780, 420)
    left, right = (52, 16) if mobile else (64, 30)
    top, bottom = (170, 64) if mobile else (96, 62)
    plot_w, plot_h = width - left - right, height - top - bottom

    counts = [count for _, count in ranked]
    max_y = max(1000, math.ceil(max(counts) * 1.06 / 500) * 500)
    bar_w = plot_w / len(counts)
    top_n = data["top_1_percent_tenant_count"]
    share_pct = round(data["top_1_percent_tenant_share"] * 100, 2)
    zero_count = data["tenants_with_zero_events"]

    labels = {
        "en": {
            "title": "One percent of tenants own 41% of events",
            "titleMobile": "Hot keys are not a detail",
            "subtitle": f"Deterministic fixture: 500 tenants, 20,000 events, Zipf 1.1, seed {data['seed']}",
            "subtitleMobile": "500 tenants · 20,000 events · Zipf 1.1",
            "x": "tenants sorted by event count (rank)",
            "y": "seeded events",
            "hot": f"top 1% — {top_n} tenants, {share_pct}% of events",
            "cold": "the other 99%",
            "peak": f"{data['hottest_tenant']}: {fmt_int(data['hottest_tenant_events'], lang)} events",
            "tail": f"median tenant: {fmt_int(data['median_tenant_events'], lang)} events · {zero_count} tenant{'s' if zero_count != 1 else ''} got none",
        },
        "es": {
            "title": "El 1% de los tenants concentra el 41% de los eventos",
            "titleMobile": "Las hot keys no son un detalle",
            "subtitle": f"Fixture determinista: 500 tenants, 20.000 eventos, Zipf 1,1, seed {data['seed']}",
            "subtitleMobile": "500 tenants · 20.000 eventos · Zipf 1,1",
            "x": "tenants ordenados por eventos (rank)",
            "y": "eventos sembrados",
            "hot": f"top 1% — {top_n} tenants, {str(share_pct).replace('.', ',')}% de los eventos",
            "cold": "el otro 99%",
            "peak": f"{data['hottest_tenant']}: {fmt_int(data['hottest_tenant_events'], lang)} eventos",
            "tail": f"tenant mediano: {fmt_int(data['median_tenant_events'], lang)} eventos · {zero_count} tenant{'s' if zero_count != 1 else ''} sin eventos",
        },
    }[lang]

    def x(rank):
        return left + rank * bar_w

    def y(value):
        return top + plot_h - (value / max_y) * plot_h

    fs = 10.5 if mobile else 10
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(labels["title"])}</title>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{left}" y="25" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#111827">{esc(labels["titleMobile"] if mobile else labels["title"])}</text>',
        f'<text x="{left}" y="44" font-family="Arial,sans-serif" font-size="11" fill="#4b5563">{esc(labels["subtitleMobile"] if mobile else labels["subtitle"])}</text>',
    ]

    for frac in [0, 0.25, 0.5, 0.75, 1]:
        yy = top + plot_h * frac
        value = max_y * (1 - frac)
        parts.append(f'<line x1="{left}" x2="{width-right}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left-8}" y="{yy+4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="{fs}" fill="#6b7280">{fmt_int(round(value), lang)}</text>')

    for rank, count in enumerate(counts):
        color = "#dc2626" if rank < top_n else "#93c5fd"
        bar_height = max(0.8, top + plot_h - y(count))
        parts.append(f'<rect x="{x(rank):.2f}" y="{y(count):.1f}" width="{max(0.5, bar_w - 0.35):.2f}" height="{bar_height:.1f}" fill="{color}"/>')

    boundary_x = x(top_n)
    parts.append(f'<line x1="{boundary_x:.1f}" x2="{boundary_x:.1f}" y1="{top}" y2="{top+plot_h}" stroke="#dc2626" stroke-width="1.2" stroke-dasharray="3 4"/>')

    for tick in ([1, 100, 200, 300, 400, 500] if not mobile else [1, 250, 500]):
        tx = x(tick - 1) + bar_w / 2
        parts.append(f'<text x="{tx:.1f}" y="{height-40}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{fs}" fill="#6b7280">{tick}</text>')
    parts.append(f'<text x="{left+plot_w/2}" y="{height-12}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{11.5 if mobile else 11}" fill="#374151">{esc(labels["x"])}</text>')
    parts.append(f'<text transform="translate(16 {top+plot_h/2}) rotate(-90)" text-anchor="middle" font-family="Arial,sans-serif" font-size="{11.5 if mobile else 11}" fill="#374151">{esc(labels["y"])}</text>')

    if mobile:
        legend_rows = [(left, 68, "#dc2626", labels["hot"]), (left, 88, "#93c5fd", labels["cold"])]
        note_y = [112, 132]
    else:
        legend_rows = [(left, 62, "#dc2626", labels["hot"]), (left + 300, 62, "#93c5fd", labels["cold"])]
        note_y = [80]

    for lx, ly, color, text in legend_rows:
        parts.append(f'<rect x="{lx}" y="{ly-9}" width="14" height="10" fill="{color}"/>')
        parts.append(f'<text x="{lx+20}" y="{ly}" font-family="Arial,sans-serif" font-size="{11 if mobile else 10.5}" fill="#374151">{esc(text)}</text>')

    parts.append(f'<text x="{left}" y="{note_y[0]}" font-family="Arial,sans-serif" font-size="{11 if mobile else 10.5}" font-weight="600" fill="#111827">{esc(labels["peak"])}</text>')
    tail_y = note_y[1] if mobile else note_y[0]
    tail_x = left if mobile else left + 300
    parts.append(f'<text x="{tail_x}" y="{tail_y}" font-family="Arial,sans-serif" font-size="{11 if mobile else 10.5}" fill="#4b5563">{esc(labels["tail"])}</text>')

    parts.append('</svg>')
    return "\n".join(parts)


def main():
    data, ranked = build_dataset()
    dataset = {k: v for k, v in data.items()}
    (RESULTS / "tenant-skew.json").write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {RESULTS / 'tenant-skew.json'}")

    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = "mobile" if mobile else "desktop"
            lang_suffix = ".es" if lang == "es" else ""
            path = RESULTS / f"tenant-skew-{suffix}{lang_suffix}.svg"
            path.write_text(skew_chart(data, ranked, mobile=mobile, lang=lang), encoding="utf-8")
            print(f"wrote {path}")


if __name__ == "__main__":
    main()
