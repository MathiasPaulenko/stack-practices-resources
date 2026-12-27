"""Render corpus figures (EN/ES, desktop/mobile) from the measured CSV.

Data source: results/corpus-YYYYMMDD.csv produced by corpus/analyze.py.
The measurement date is derived from the CSV filename — it is a fact
about the data, so it is never written by hand here.

Run: python render_corpus_figures.py
"""
import csv
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
FIGURES = ROOT / "results" / "figures"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
GREEN = "#0f766e"
AMBER = "#d97706"
BLUE = "#2563eb"
RED = "#dc2626"

plt.rcParams.update({
    "font.family": "Segoe UI",
    "text.color": INK,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": INK,
    "figure.facecolor": "white",
    "axes.facecolor": CARD,
})

SHORT_NAMES = {
    "dotnet/eShop": "dotnet/eShop",
    "kgrzybek/modular-monolith-with-ddd": "modular-monolith-with-ddd",
    "citerus/dddsample-core": "dddsample-core",
    "VaughnVernon/IDDD_Samples": "IDDD_Samples",
    "Sairyss/domain-driven-hexagon": "domain-driven-hexagon",
    "cosmicpython/code": "cosmicpython/code",
}

LABELS = {
    "en": {
        "f1_title": "How much of a DDD reference implementation is actually domain code",
        "f1_sub": "Share of source LOC inside the domain layer, per repository — measured {date}",
        "f1_x": "domain LOC as % of the repository's {lang} sources",
        "f2_title": "Where the tests go: domain vs everything else",
        "f2_sub": "Test files exercising the domain layer vs all other test files — measured {date}",
        "domain_tests": "domain test files",
        "other_tests": "other test files",
        "footer": "Source: corpus analysis of the six pinned repositories · scripts, CSV and methodology in the companion repository",
        "micro": "microservice-flavored",
        "mono": "monolith-flavored",
    },
    "es": {
        "f1_title": "Cuánto de una implementación de referencia DDD es realmente código de dominio",
        "f1_sub": "Porcentaje de LOC fuente dentro de la capa de dominio, por repositorio — medido {date}",
        "f1_x": "LOC de dominio como % de las fuentes {lang} del repositorio",
        "f2_title": "Adónde van los tests: dominio vs todo lo demás",
        "f2_sub": "Archivos de test que ejercitan la capa de dominio vs el resto de archivos de test — medido {date}",
        "domain_tests": "tests de dominio",
        "other_tests": "otros tests",
        "footer": "Fuente: análisis de corpus de los seis repositorios pineados · scripts, CSV y metodología en el repositorio companion",
        "micro": "sabor microservicio",
        "mono": "sabor monolito",
    },
}


def load_rows():
    csvs = sorted(RESULTS.glob("corpus-*.csv"))
    if not csvs:
        sys.exit("No corpus CSV found — run corpus/analyze.py first")
    path = csvs[-1]
    match = re.search(r"corpus-(\d{4})(\d{2})(\d{2})\.csv", path.name)
    date = f"{match.group(1)}-{match.group(2)}-{match.group(3)}" if match else "unknown date"
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        for key in ("domain_share_pct", "domain_test_files", "test_files"):
            row[key] = float(row[key])
    return rows, date


def style_ax(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def render_figure1(rows, date, lang, mobile):
    labels = LABELS[lang]
    ordered = sorted(rows, key=lambda r: r["domain_share_pct"])
    names = [SHORT_NAMES.get(r["repo"], r["repo"]) for r in ordered]
    values = [r["domain_share_pct"] for r in ordered]
    colors = [GREEN] * len(ordered)

    width, height = (4.6, 5.4) if mobile else (9.2, 4.4)
    fig, ax = plt.subplots(figsize=(width, height))
    bars = ax.barh(names, values, color=colors, height=0.62)
    for bar, value in zip(bars, values):
        ax.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2,
                f"{value:.1f}%", va="center", fontsize=9, color=INK)
    style_ax(ax)
    ax.set_xlim(0, max(values) * 1.18)
    ax.set_xlabel(labels["f1_x"].format(lang="C#/Java/TS/Python"))
    fig.suptitle(labels["f1_title"], fontsize=12.5, fontweight="bold", x=0.02, ha="left")
    ax.set_title(labels["f1_sub"].format(date=date), fontsize=9.5, color=MUTED, loc="left", pad=10)

    fig.text(0.02, 0.01, labels["footer"], fontsize=7.2, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 0.93))
    return fig


def render_figure2(rows, date, lang, mobile):
    labels = LABELS[lang]
    ordered = sorted(rows, key=lambda r: r["domain_test_files"] / max(r["test_files"], 1))
    names = [SHORT_NAMES.get(r["repo"], r["repo"]) for r in ordered]
    domain_tests = [r["domain_test_files"] for r in ordered]
    other_tests = [r["test_files"] - r["domain_test_files"] for r in ordered]

    width, height = (4.6, 5.4) if mobile else (9.2, 4.4)
    fig, ax = plt.subplots(figsize=(width, height))
    ax.barh(names, domain_tests, color=GREEN, height=0.62, label=labels["domain_tests"])
    ax.barh(names, other_tests, left=domain_tests, color=GRID, height=0.62, label=labels["other_tests"])
    for i, (dt, tt) in enumerate(zip(domain_tests, [r["test_files"] for r in ordered])):
        ax.text(dt + tt + 2.5, i, f"{int(dt)}/{int(tt)}", va="center", fontsize=9, color=INK)
    style_ax(ax)
    ax.set_xlim(0, max(r["test_files"] for r in ordered) * 1.22)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, fontsize=8.5, frameon=False)
    fig.suptitle(labels["f2_title"], fontsize=12.5, fontweight="bold", x=0.02, ha="left")
    ax.set_title(labels["f2_sub"].format(date=date), fontsize=9.5, color=MUTED, loc="left", pad=10)
    fig.text(0.02, 0.01, labels["footer"], fontsize=7.2, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 0.93))
    return fig


def main():
    rows, date = load_rows()
    FIGURES.mkdir(parents=True, exist_ok=True)
    written = []
    for figure_id, renderer in (("ddd-corpus-domain-share", render_figure1), ("ddd-corpus-test-composition", render_figure2)):
        for lang in ("en", "es"):
            for mobile, suffix in ((False, ""), (True, "-mobile")):
                fig = renderer(rows, date, lang, mobile)
                suffix_lang = ".es" if lang == "es" else ""
                name = f"{figure_id}{suffix}{suffix_lang}.svg"
                fig.savefig(FIGURES / name, format="svg", bbox_inches="tight")
                plt.close(fig)
                written.append(name)
    print("\n".join(written))


if __name__ == "__main__":
    main()
