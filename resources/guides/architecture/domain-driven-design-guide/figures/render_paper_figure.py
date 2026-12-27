"""Render the arXiv:2607.06471 population figure (EN/ES, desktop/mobile).

Data source: the paper's reported percentages, as transcribed in
results/evidence-notes.md. The "other languages" share is not reported
directly — it is computed as the remainder to 100% and labeled as such.

Run: python render_paper_figure.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
FIGURES = ROOT / "results" / "figures"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
GREEN = "#0f766e"
AMBER = "#d97706"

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

# Reported in arXiv:2607.06471 (2,502 verified repos) — see evidence-notes.md
LANG = [("C#", 34), ("TypeScript", 18), ("Java", 16)]
OTHER = 100 - sum(v for _, v in LANG)  # computed remainder, labeled as such
NO_DOMAIN = 25.3  # reported exact: no documented business domain

LABELS = {
    "en": {
        "title": "The verified DDD population, by language and by documented domain",
        "sub": "2,502 repositories — arXiv:2607.06471 (2026), percentages as reported",
        "lang_panel": "primary language of verified DDD repos (%)",
        "domain_panel": "share with no documented business domain",
        "other": "other languages\n(remainder)",
        "no_domain": "no documented\ndomain",
        "rest": "documented",
        "footer": "Source: arXiv:2607.06471 corpus of 2,502 verified DDD repositories · 'other' computed as the remainder to 100%",
    },
    "es": {
        "title": "La población DDD verificada, por lenguaje y por dominio documentado",
        "sub": "2.502 repositorios — arXiv:2607.06471 (2026), porcentajes según lo reportado",
        "lang_panel": "lenguaje principal de los repos DDD verificados (%)",
        "domain_panel": "proporción sin dominio de negocio documentado",
        "other": "otros lenguajes\n(resto)",
        "no_domain": "sin dominio\ndocumentado",
        "rest": "documentado",
        "footer": "Fuente: corpus arXiv:2607.06471 de 2.502 repositorios DDD verificados · 'otros' calculado como resto hasta 100%",
    },
}


def render(lang: str, mobile: bool) -> Path:
    t = LABELS[lang]
    if mobile:
        figsize, fontsize, dpi = (6.2, 4.9), 10.5, 100
    else:
        figsize, fontsize, dpi = (8.6, 3.4), 11, 100

    fig = plt.figure(figsize=figsize, dpi=dpi)
    fig.text(0.035, 0.945, t["title"], fontsize=fontsize + 2.5, fontweight="bold", color=INK, va="top")
    fig.text(0.035, 0.885, t["sub"], fontsize=fontsize - 1.5, color=MUTED, va="top")

    if mobile:
        ax_lang = fig.add_axes([0.30, 0.42, 0.64, 0.30])
        ax_dom = fig.add_axes([0.30, 0.10, 0.64, 0.16])
    else:
        ax_lang = fig.add_axes([0.16, 0.16, 0.40, 0.52])
        ax_dom = fig.add_axes([0.68, 0.16, 0.28, 0.52])

    # language panel
    names = [n for n, _ in LANG] + [t["other"]]
    vals = [v for _, v in LANG] + [OTHER]
    colors = [GREEN, GREEN, GREEN, "#94a3b8"]
    bars = ax_lang.barh(range(len(vals)), vals, color=colors, height=0.62)
    ax_lang.set_yticks(range(len(vals)))
    ax_lang.set_yticklabels(names, fontsize=fontsize - 1)
    ax_lang.invert_yaxis()
    ax_lang.set_xlim(0, 40)
    ax_lang.set_title(t["lang_panel"], fontsize=fontsize - 1.5, color=MUTED, pad=8)
    for bar, v in zip(bars, vals):
        ax_lang.text(bar.get_width() + 0.8, bar.get_y() + bar.get_height() / 2,
                     f"~{v}%" if v != OTHER else f"{v}%", va="center", fontsize=fontsize - 1, color=INK)
    ax_lang.grid(axis="x", color=GRID, linewidth=0.8)
    ax_lang.set_axisbelow(True)
    for spine in ("top", "right"):
        ax_lang.spines[spine].set_visible(False)

    # domain panel: single stacked bar
    ax_dom.barh([0], [100 - NO_DOMAIN], color=GREEN, height=0.5)
    ax_dom.barh([0], [NO_DOMAIN], left=[100 - NO_DOMAIN], color=AMBER, height=0.5)
    ax_dom.text((100 - NO_DOMAIN) / 2, 0, t["rest"] + f"\n{100 - NO_DOMAIN:.1f}%",
                ha="center", va="center", fontsize=fontsize - 1.5, color="white", fontweight="bold")
    ax_dom.text(100 - NO_DOMAIN / 2, 0, f"{NO_DOMAIN}%", ha="center", va="center",
                fontsize=fontsize - 2, color="white", fontweight="bold")
    ax_dom.set_xlim(0, 100)
    ax_dom.set_ylim(-0.9, 0.9)
    ax_dom.set_yticks([])
    ax_dom.set_xticks([0, 25, 50, 75, 100])
    ax_dom.tick_params(labelsize=fontsize - 2.5)
    ax_dom.set_title(t["domain_panel"], fontsize=fontsize - 1.5, color=MUTED, pad=8)
    ax_dom.text(100 - NO_DOMAIN / 2, -0.62, t["no_domain"], ha="center", va="top",
                fontsize=fontsize - 2.5, color=AMBER)
    for spine in ("top", "right", "left"):
        ax_dom.spines[spine].set_visible(False)

    fig.text(0.035, 0.015, t["footer"], fontsize=fontsize - 3, color=MUTED, va="bottom")

    suffix = "-mobile" if mobile else ""
    es = ".es" if lang == "es" else ""
    out = FIGURES / f"ddd-paper-language-share{suffix}{es}.svg"
    fig.savefig(out, format="svg", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(out.name)
    return out


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "es"):
        for mobile in (False, True):
            render(lang, mobile)
