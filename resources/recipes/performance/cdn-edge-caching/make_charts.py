"""Generate localized SVG charts from the cache-key measurements."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "outputs"
CHART_DIR = OUTPUT_DIR / "charts"

POLICIES = ["raw-query+cookie", "raw-query", "sorted-query", "strip-tracking", "ignore-all-query"]

TEXT = {
    "en": {
        "title": "Cache keys decide hit ratio",
        "subtitle": "50,000 deterministic requests against 240 versioned assets; one logical edge cache, no eviction.",
        "xlabel": "Cache entries created (log scale; lower is better)",
        "xlabel_mobile": "Cache entries created, log scale",
        "entries": "entries",
        "hits": "hit ratio",
        "floor": "240 assets = minimum possible entries",
        "footer": "Source: cache_key_lab.py, fixed seed 20270102. Policies are analytical models, not vendor internals.",
        "labels": {
            "raw-query+cookie": "Raw query + cookie",
            "raw-query": "Raw query string",
            "sorted-query": "Sorted query string",
            "strip-tracking": "Tracking stripped",
            "ignore-all-query": "Query ignored",
        },
        "mobile_labels": {
            "raw-query+cookie": "Raw + cookie",
            "raw-query": "Raw query",
            "sorted-query": "Sorted query",
            "strip-tracking": "Tracking stripped",
            "ignore-all-query": "Query ignored",
        },
    },
    "es": {
        "title": "La cache key decide el hit ratio",
        "subtitle": "50.000 requests deterministas contra 240 assets versionados; una caché edge lógica, sin eviction.",
        "xlabel": "Entradas de caché creadas (escala logarítmica; menos es mejor)",
        "xlabel_mobile": "Entradas de caché, escala logarítmica",
        "entries": "entradas",
        "hits": "hit ratio",
        "floor": "240 assets = mínimo posible de entradas",
        "footer": "Fuente: cache_key_lab.py, seed fija 20270102. Las políticas son modelos analíticos, no internals de proveedores.",
        "labels": {
            "raw-query+cookie": "Query cruda + cookie",
            "raw-query": "Query string cruda",
            "sorted-query": "Query string ordenada",
            "strip-tracking": "Sin tracking",
            "ignore-all-query": "Query ignorada",
        },
        "mobile_labels": {
            "raw-query+cookie": "Cruda + cookie",
            "raw-query": "Query cruda",
            "sorted-query": "Query ordenada",
            "strip-tracking": "Sin tracking",
            "ignore-all-query": "Query ignorada",
        },
    },
}

COLORS = ["#dc2626", "#ea580c", "#d97706", "#2563eb", "#059669"]


def format_int(value: int, lang: str) -> str:
    rendered = f"{value:,}"
    return rendered.replace(",", ".") if lang == "es" else rendered


def format_compact(value: int, lang: str) -> str:
    if value < 1000:
        return format_int(value, lang)
    rendered = f"{value / 1000:.1f}k"
    return rendered.replace(".", ",") if lang == "es" else rendered


def format_ratio(value: float, lang: str) -> str:
    rendered = f"{value:.1%}"
    return rendered.replace(".", ",") if lang == "es" else rendered


def render(lang: str, mobile: bool, results: dict[str, dict]) -> None:
    text = TEXT[lang]
    label_source = text["mobile_labels"] if mobile else text["labels"]
    labels = [label_source[policy] for policy in POLICIES]
    entries = [int(results[policy]["cache_entries"]) for policy in POLICIES]
    hit_ratios = [float(results[policy]["hit_ratio"]) for policy in POLICIES]

    width, height = (5.0, 7.22) if mobile else (9.0, 5.2)
    fig, ax = plt.subplots(figsize=(width, height), dpi=100)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    bars = ax.barh(range(len(POLICIES)), entries, color=COLORS, height=0.58)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_yticks(range(len(POLICIES)), labels=labels)
    ax.set_xlabel(text["xlabel_mobile"] if mobile else text["xlabel"], fontsize=9 if mobile else 10, color="#5f6b7a", labelpad=8)
    ax.tick_params(axis="y", labelsize=9.2 if mobile else 10.5, colors="#172033", length=0)
    ax.tick_params(axis="x", labelsize=8 if mobile else 9, colors="#5f6b7a")
    ax.grid(axis="x", color="#dbe2ea", linewidth=0.8, alpha=0.85)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)

    xmax = max(entries) * 5
    ax.set_xlim(180, xmax)
    title_size = 14.5 if mobile else 18
    subtitle_size = 9 if mobile else 11
    left = 0.04 if mobile else 0.025
    fig.text(left, 0.965 if mobile else 0.955, text["title"], fontsize=title_size, fontweight="bold", color="#172033")
    subtitle = textwrap.fill(text["subtitle"], width=54) if mobile else text["subtitle"]
    fig.text(left, 0.915 if mobile else 0.915, subtitle, fontsize=subtitle_size, color="#5f6b7a", linespacing=1.35)

    for index, bar in enumerate(bars):
        ratio_text = format_ratio(hit_ratios[index], lang)
        if mobile:
            label = f"{format_compact(entries[index], lang)} · {ratio_text}"
        else:
            label = f"{format_int(entries[index], lang)} {text['entries']} · {ratio_text}"
        ax.text(
            entries[index] * 1.12,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center",
            ha="left",
            fontsize=8.8 if mobile else 9.5,
            color="#172033",
        )

    ax.axvline(240, color="#059669", linestyle="--", linewidth=1.1, alpha=0.75)
    ax.text(245, -0.38, text["floor"], fontsize=7.8 if mobile else 8.7, color="#047857", va="center")
    footer = textwrap.fill(text["footer"], width=68) if mobile else text["footer"]
    fig.text(left, 0.025, footer, fontsize=7.8 if mobile else 8.2, color="#6b7280", linespacing=1.35)

    if mobile:
        fig.subplots_adjust(left=0.31, right=0.96, top=0.82, bottom=0.16)
    else:
        fig.subplots_adjust(left=0.26, right=0.96, top=0.78, bottom=0.22)

    suffix = "-mobile" if mobile else ""
    destination = CHART_DIR / f"cache-key-impact-{lang}{suffix}.svg"
    fig.savefig(destination, format="svg", metadata={"Date": None})
    plt.close(fig)


def main() -> int:
    data = json.loads((OUTPUT_DIR / "cache-key-results.json").read_text(encoding="utf-8"))
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "es"):
        for mobile in (False, True):
            render(lang, mobile, data["results"])
    for path in sorted(CHART_DIR.glob("cache-key-impact-*.svg")):
        print(path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
