"""Generate localized SVG charts from the MongoDB indexing lab outputs."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
CHARTS = OUTPUTS / "charts"

ESR_TEXT = {
    "en": {
        "title": "Index order changes the execution plan",
        "mobile_title": "Index order changes the plan",
        "subtitle": "Index keys plus documents examined for the same paginated orders query on 80,000 deterministic documents.",
        "xlabel": "Keys + documents examined (log scale; lower is better)",
        "xlabel_mobile": "Keys + docs examined, log scale",
        "docs": "keys+docs",
        "labels": {
            "no_index": "No index · COLLSCAN",
            "wrong_order": "Equality + range before sort",
            "esr": "ESR order",
        },
        "mobile_labels": {
            "no_index": "No index",
            "wrong_order": "Range before sort",
            "esr": "ESR order",
        },
        "footer": "Source: esr-explain.json measured {date} on MongoDB {version} in Docker; query limited to 200 rows.",
    },
    "es": {
        "title": "El orden del índice cambia el plan",
        "mobile_title": "El orden del índice cambia el plan",
        "subtitle": "Claves de índice más documentos examinados para la misma query paginada sobre 80.000 documentos.",
        "xlabel": "Claves + documentos examinados (escala log; menos es mejor)",
        "xlabel_mobile": "Claves + docs, escala log",
        "docs": "claves+docs",
        "labels": {
            "no_index": "Sin índice · COLLSCAN",
            "wrong_order": "Igualdad + rango antes del sort",
            "esr": "Orden ESR",
        },
        "mobile_labels": {
            "no_index": "Sin índice",
            "wrong_order": "Rango antes del sort",
            "esr": "Orden ESR",
        },
        "footer": "Fuente: esr-explain.json medido el {date} en MongoDB {version} en Docker; query limitada a 200 filas.",
    },
}

WRITE_TEXT = {
    "en": {
        "title": "Write cost grows with index count",
        "mobile_title": "Write cost by index count",
        "subtitle": "Indexed-field updates are the primary signal. Insert timings are directional; median of {rounds} rounds.",
        "throughput": "Operations per second",
        "size": "Total index size (MB)",
        "insert": "insert · directional",
        "update": "update · indexed fields",
        "xlabel": "Secondary indexes besides _id",
        "footer": "Source: write-cost.json measured {date} on MongoDB {version}; local Docker shape, not production capacity.",
    },
    "es": {
        "title": "El coste de escritura crece con el número de índices",
        "mobile_title": "Coste de escritura por índices",
        "subtitle": "Los updates de campos indexados son la señal principal. Los inserts son orientativos; mediana de {rounds} rondas.",
        "throughput": "Operaciones por segundo",
        "size": "Tamaño total de índices (MB)",
        "insert": "insert · orientativo",
        "update": "update · campos indexados",
        "xlabel": "Índices secundarios además de _id",
        "footer": "Fuente: write-cost.json medido el {date} en MongoDB {version}; forma local en Docker, no capacidad de producción.",
    },
}

COLORS = {
    "no_index": "#dc2626",
    "wrong_order": "#d97706",
    "esr": "#059669",
    "insert": "#2563eb",
    "update": "#ea580c",
    "size": "#7c3aed",
}


def load_json(name: str) -> dict:
    return json.loads((OUTPUTS / name).read_text(encoding="utf-8"))


def format_int(value: float, lang: str) -> str:
    rendered = f"{int(round(value)):,}"
    return rendered.replace(",", ".") if lang == "es" else rendered


def format_decimal(value: float, lang: str) -> str:
    rendered = f"{value:.1f}"
    return rendered.replace(".", ",") if lang == "es" else rendered


def format_compact(value: float, lang: str) -> str:
    if value < 1000:
        return format_int(value, lang)
    rendered = f"{value / 1000:.1f}k"
    return rendered.replace(".", ",") if lang == "es" else rendered


def base_figure(mobile: bool):
    width, height = (5.0, 7.22) if mobile else (9.0, 5.2)
    fig = plt.figure(figsize=(width, height), dpi=100)
    fig.patch.set_facecolor("white")
    return fig


def finish_figure(fig, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="svg", metadata={"Date": None})
    plt.close(fig)


def render_esr(lang: str, mobile: bool, esr: dict, methodology: dict) -> None:
    text = ESR_TEXT[lang]
    order = ["no_index", "wrong_order", "esr"]
    values = [
        esr["configurations"][key]["executionStats"]["totalKeysExamined"]
        + esr["configurations"][key]["executionStats"]["totalDocsExamined"]
        for key in order
    ]
    values = [max(1, value) for value in values]
    labels = [(text["mobile_labels"] if mobile else text["labels"])[key] for key in order]

    fig = base_figure(mobile)
    if mobile:
        ax = fig.add_axes([0.32, 0.15, 0.62, 0.64])
    else:
        ax = fig.add_axes([0.27, 0.20, 0.67, 0.56])
    ax.set_facecolor("white")
    bars = ax.barh(range(len(order)), values, color=[COLORS[key] for key in order], height=0.56)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_yticks(range(len(order)), labels=labels)
    ax.set_xlabel(text["xlabel_mobile"] if mobile else text["xlabel"], fontsize=9 if mobile else 10, color="#5f6b7a", labelpad=8)
    ax.tick_params(axis="y", labelsize=9.2 if mobile else 10.5, colors="#172033", length=0)
    ax.tick_params(axis="x", labelsize=8 if mobile else 9, colors="#5f6b7a")
    ax.grid(axis="x", color="#dbe2ea", linewidth=0.8, alpha=0.85)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.set_xlim(80, max(values) * 5)
    for index, bar in enumerate(bars):
        magnitude = format_compact(values[index], lang) if mobile else format_int(values[index], lang)
        label = magnitude if mobile else f"{magnitude} {text['docs']}"
        ax.text(values[index] * 1.12, bar.get_y() + bar.get_height() / 2, label, va="center", fontsize=8.8 if mobile else 9.5, color="#172033")

    left = 0.04 if mobile else 0.025
    fig.text(left, 0.965 if mobile else 0.955, text["mobile_title"] if mobile else text["title"], fontsize=14.5 if mobile else 18, fontweight="bold", color="#172033")
    subtitle = textwrap.fill(text["subtitle"], width=54) if mobile else text["subtitle"]
    fig.text(left, 0.915, subtitle, fontsize=9 if mobile else 11, color="#5f6b7a", linespacing=1.35)
    footer = text["footer"].format(date=methodology["measuredAt"], version=methodology["mongoServerVersion"])
    footer = textwrap.fill(footer, width=70) if mobile else footer
    fig.text(left, 0.025, footer, fontsize=7.8 if mobile else 8.2, color="#6b7280", linespacing=1.35)

    suffix = "-mobile" if mobile else ""
    finish_figure(fig, CHARTS / f"mongodb-indexing-esr-impact-{lang}{suffix}.svg")


def render_write(lang: str, mobile: bool, write_cost: dict, methodology: dict) -> None:
    text = WRITE_TEXT[lang]
    rows = write_cost["configurations"]
    x_values = [row["indexCount"] for row in rows]
    insert_ops = [row["insert"]["operationsPerSecond"] for row in rows]
    update_ops = [row["update"]["operationsPerSecond"] for row in rows]
    sizes_mb = [row["totalIndexSizeBytes"] / (1024 * 1024) for row in rows]

    fig = base_figure(mobile)
    if mobile:
        ax_ops = fig.add_axes([0.18, 0.55, 0.76, 0.25])
        ax_size = fig.add_axes([0.18, 0.15, 0.76, 0.24])
    else:
        ax_ops = fig.add_axes([0.09, 0.20, 0.38, 0.55])
        ax_size = fig.add_axes([0.58, 0.20, 0.34, 0.55])

    for ax in (ax_ops, ax_size):
        ax.set_facecolor("white")
        ax.grid(axis="y", color="#dbe2ea", linewidth=0.8, alpha=0.85)
        ax.set_axisbelow(True)
        ax.tick_params(axis="both", labelsize=8 if mobile else 9, colors="#5f6b7a")
        for spine in ax.spines.values():
            spine.set_visible(False)

    insert_round_ops = [
        [row["insert"]["operationsPerRound"] / elapsed for elapsed in row["insert"]["timesSeconds"]]
        for row in rows
    ]
    update_round_ops = [
        [row["update"]["operationsPerRound"] / elapsed for elapsed in row["update"]["timesSeconds"]]
        for row in rows
    ]
    ax_ops.fill_between(
        x_values,
        [min(series) for series in insert_round_ops],
        [max(series) for series in insert_round_ops],
        color=COLORS["insert"],
        alpha=0.10,
        linewidth=0,
    )
    ax_ops.fill_between(
        x_values,
        [min(series) for series in update_round_ops],
        [max(series) for series in update_round_ops],
        color=COLORS["update"],
        alpha=0.12,
        linewidth=0,
    )
    ax_ops.plot(x_values, insert_ops, color=COLORS["insert"], marker="o", linewidth=1.8, linestyle="--", label=text["insert"])
    ax_ops.plot(x_values, update_ops, color=COLORS["update"], marker="o", linewidth=2.4, label=text["update"])
    ax_ops.set_xticks(x_values)
    ax_ops.set_ylabel(text["throughput"], fontsize=9 if mobile else 10, color="#5f6b7a")
    ax_ops.legend(frameon=False, fontsize=8 if mobile else 9, loc="best")

    bars = ax_size.bar([str(value) for value in x_values], sizes_mb, color=COLORS["size"], width=0.58)
    ax_size.set_ylabel(text["size"], fontsize=9 if mobile else 10, color="#5f6b7a")
    ax_size.set_xlabel(text["xlabel"], fontsize=8.5 if mobile else 9.5, color="#5f6b7a", labelpad=7)
    for bar, size in zip(bars, sizes_mb):
        ax_size.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 1.03, format_decimal(size, lang), ha="center", va="bottom", fontsize=8 if mobile else 9, color="#172033")
    ax_size.set_ylim(0, max(sizes_mb) * 1.25)

    left = 0.04 if mobile else 0.025
    fig.text(left, 0.972 if mobile else 0.965, text["mobile_title"] if mobile else text["title"], fontsize=14.5 if mobile else 18, fontweight="bold", color="#172033", va="top")
    subtitle_text = text["subtitle"].format(rounds=write_cost["roundsPerConfiguration"])
    subtitle = textwrap.fill(subtitle_text, width=48 if mobile else 105)
    fig.text(left, 0.900 if mobile else 0.895, subtitle, fontsize=9 if mobile else 11, color="#5f6b7a", linespacing=1.35, va="top")
    footer = text["footer"].format(date=methodology["measuredAt"], version=methodology["mongoServerVersion"])
    footer = textwrap.fill(footer, width=70) if mobile else footer
    fig.text(left, 0.025, footer, fontsize=7.8 if mobile else 8.2, color="#6b7280", linespacing=1.35)

    suffix = "-mobile" if mobile else ""
    finish_figure(fig, CHARTS / f"mongodb-indexing-write-cost-{lang}{suffix}.svg")


def main() -> None:
    esr = load_json("esr-explain.json")
    write_cost = load_json("write-cost.json")
    methodology = load_json("methodology.json")
    for lang in ["en", "es"]:
        for mobile in [False, True]:
            render_esr(lang, mobile, esr, methodology)
            render_write(lang, mobile, write_cost, methodology)
    print(f"wrote {len(list(CHARTS.glob('*.svg')))} charts")


if __name__ == "__main__":
    main()
