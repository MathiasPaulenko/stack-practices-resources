"""Render the change-cost figures from the measured datasets.

Reads ../change-lab/results/change-cost-matrix.json (produced by the lab
harness, never written by hand) and generates four SVG variants per
figure: desktop/mobile x EN/ES, following the site palette. The measured
date comes from methodology.measuredAt in the dataset — it is a fact
about the measurement, not a literal in this script.

Usage: python render_figures.py [output-dir]
Default output dir: ./out
"""

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

FONT = "Inter, Arial, sans-serif"
INK = "#172033"
MUTED = "#5d6b82"
LINE = "#d8e0ea"
BLUE = "#2f6f9f"
AMBER = "#b7791f"

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "change-lab" / "results" / "change-cost-matrix.json"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "out"

COPY = {
    "en": {
        "cost_title": "What a change costs in each architecture",
        "cost_sub": "Lines changed in existing files per change request · measured {date}",
        "cost_source": "Source: change-lab/results/change-cost-matrix.json · 3 languages, mean and range",
        "coupled": "coupled",
        "solid": "solid-guided",
        "scenarios": {
            "add-capped-discount": "add a capped-percent discount",
            "preview-totals": "preview totals without side effects",
            "add-sms-channel": "add an SMS channel",
        },
        "zero": "zero — pricing was already pure",
        "base_title": "The price paid before any change arrives",
        "base_sub": "Non-empty lines of code in the baseline, per language · measured {date}",
        "base_source": "Source: change-lab/results/change-cost-matrix.json · baselines",
        "languages": {"python": "Python", "java": "Java", "typescript": "TypeScript"},
        "sms_title": "Where the SMS-channel cost actually sits",
        "sms_sub": "Lines written to add the SMS channel, split by where they land · measured {date}",
        "sms_sub_short": "Lines written for the SMS change by destination · measured {date}",
        "sms_source": "Source: change-lab/results/change-cost-matrix.json · add-sms-channel cells",
        "sms_existing": "modified in existing files",
        "sms_new": "added in new files",
        "sms_total": "total",
    },
    "es": {
        "cost_title": "Lo que cuesta un cambio en cada arquitectura",
        "cost_sub": "Líneas modificadas en archivos existentes por petición de cambio · medido {date}",
        "cost_source": "Fuente: change-lab/results/change-cost-matrix.json · 3 lenguajes, media y rango",
        "coupled": "acoplada",
        "solid": "guiada por SOLID",
        "scenarios": {
            "add-capped-discount": "añadir descuento porcentual con tope",
            "preview-totals": "previsualizar totales sin efectos laterales",
            "add-sms-channel": "añadir canal SMS",
        },
        "zero": "cero — el pricing ya era puro",
        "base_title": "El precio pagado antes de que llegue ningún cambio",
        "base_sub": "Líneas no vacías del baseline, por lenguaje · medido {date}",
        "base_source": "Fuente: change-lab/results/change-cost-matrix.json · baselines",
        "languages": {"python": "Python", "java": "Java", "typescript": "TypeScript"},
        "sms_title": "Dónde se concentra realmente el coste del canal SMS",
        "sms_sub": "Líneas escritas para añadir el canal SMS, separadas por dónde caen · medido {date}",
        "sms_sub_short": "Líneas del cambio SMS según dónde caen · medido {date}",
        "sms_source": "Fuente: change-lab/results/change-cost-matrix.json · celdas add-sms-channel",
        "sms_existing": "modificadas en archivos existentes",
        "sms_new": "añadidas en archivos nuevos",
        "sms_total": "total",
    },
}

SCENARIOS = ["add-capped-discount", "preview-totals", "add-sms-channel"]
LANGS = ["python", "java", "typescript"]


def text(x, y, value, size=12, weight=500, fill=INK, anchor="start"):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def bar(x, y, w, h, fill, rx=2):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" rx="{rx}"/>'


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))


def scenario_stats(data):
    """Mean and (min, max) of lines changed in existing files, per scenario x variant."""
    stats = {}
    for scenario in SCENARIOS:
        stats[scenario] = {}
        for variant in ["coupled", "solid"]:
            values = [
                cell["lines_changed_in_existing_files"]
                for cell in data["cells"]
                if cell["scenario"] == scenario and cell["variant"] == variant
            ]
            stats[scenario][variant] = {
                "mean": sum(values) / len(values),
                "min": min(values),
                "max": max(values),
            }
    return stats


def render_cost(data, lang, mobile):
    copy = COPY[lang]
    stats = scenario_stats(data)
    measured = data["methodology"]["measuredAt"]
    width = 420 if mobile else 760
    row_h = 34 if mobile else 40
    group_gap = 26 if mobile else 34
    top = 96
    height = top + len(SCENARIOS) * (row_h * 2 + group_gap) + 64
    label_w = 0 if mobile else 210
    chart_x = 24 if mobile else 24 + label_w
    chart_w = width - chart_x - 90
    max_val = max(s[v]["max"] for s in stats.values() for v in ("coupled", "solid"))
    scale = chart_w / (max_val * 1.12)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']
    parts.append(f'<rect width="{width}" height="{height}" fill="#ffffff"/>')
    parts.append(text(24, 34, copy["cost_title"], size=17 if not mobile else 15, weight=700))
    parts.append(text(24, 56, copy["cost_sub"].format(date=measured), size=12 if not mobile else 11, fill=MUTED))

    y = top
    for scenario in SCENARIOS:
        name = copy["scenarios"][scenario]
        if mobile:
            parts.append(text(24, y - 8, name, size=12, weight=600))
        else:
            parts.append(text(24, y + row_h - 2, name, size=13, weight=600))
        for i, (variant, color) in enumerate([("coupled", AMBER), ("solid", BLUE)]):
            entry = stats[scenario][variant]
            bar_y = y + i * row_h
            w = max(entry["mean"] * scale, 1.5)
            parts.append(bar(chart_x, bar_y + 6, w, row_h - 14, color))
            mean_label = f'{entry["mean"]:.1f}'.rstrip("0").rstrip(".")
            if entry["min"] == entry["max"]:
                rng = f'{entry["min"]}'
                value_label = mean_label if entry["min"] == round(entry["mean"]) else f"{mean_label} ({rng})"
            else:
                value_label = f'{mean_label} ({entry["min"]}–{entry["max"]})'
            if variant == "solid" and entry["mean"] == 0:
                value_label = copy["zero"]
            parts.append(text(chart_x + w + 8, bar_y + row_h - 11, value_label, size=11, fill=INK))
        y += row_h * 2 + group_gap

    legend_y = y - 4
    parts.append(bar(24, legend_y - 10, 12, 12, AMBER))
    parts.append(text(42, legend_y, copy["coupled"], size=11, fill=MUTED))
    parts.append(bar(130, legend_y - 10, 12, 12, BLUE))
    parts.append(text(148, legend_y, copy["solid"], size=11, fill=MUTED))
    parts.append(text(24, height - 14, copy["cost_source"], size=10, fill=MUTED))
    parts.append("</svg>")
    return "\n".join(p for p in parts if p)


def render_baseline(data, lang, mobile):
    copy = COPY[lang]
    measured = data["methodology"]["measuredAt"]
    baselines = data["baselines"]
    width = 420 if mobile else 760
    row_h = 30 if mobile else 34
    group_gap = 22 if mobile else 28
    top = 96
    height = top + len(LANGS) * (row_h * 2 + group_gap) + 64
    chart_x = 110
    chart_w = width - chart_x - 90
    max_val = max(baselines[l][v]["loc"] for l in LANGS for v in ("coupled", "solid"))
    scale = chart_w / (max_val * 1.1)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']
    parts.append(f'<rect width="{width}" height="{height}" fill="#ffffff"/>')
    parts.append(text(24, 34, copy["base_title"], size=17 if not mobile else 15, weight=700))
    parts.append(text(24, 56, copy["base_sub"].format(date=measured), size=12 if not mobile else 11, fill=MUTED))

    y = top
    for language in LANGS:
        parts.append(text(24, y + row_h, copy["languages"][language], size=13, weight=600))
        for i, (variant, color) in enumerate([("coupled", AMBER), ("solid", BLUE)]):
            loc = baselines[language][variant]["loc"]
            files = baselines[language][variant]["files"]
            bar_y = y + i * row_h
            w = max(loc * scale, 1.5)
            parts.append(bar(chart_x, bar_y + 5, w, row_h - 13, color))
            parts.append(text(chart_x + w + 8, bar_y + row_h - 10, f"{loc} · {files} files" if lang == "en" else f"{loc} · {files} archivos", size=11))
        y += row_h * 2 + group_gap

    legend_y = y - 4
    parts.append(bar(24, legend_y - 10, 12, 12, AMBER))
    parts.append(text(42, legend_y, copy["coupled"], size=11, fill=MUTED))
    parts.append(bar(130, legend_y - 10, 12, 12, BLUE))
    parts.append(text(148, legend_y, copy["solid"], size=11, fill=MUTED))
    parts.append(text(24, height - 14, copy["base_source"], size=10, fill=MUTED))
    parts.append("</svg>")
    return "\n".join(p for p in parts if p)


def sms_split(data):
    """Per language x variant: lines changed in existing files vs added in new files."""
    out = {}
    for language in LANGS:
        out[language] = {}
        for variant in ["coupled", "solid"]:
            cell = next(
                c for c in data["cells"]
                if c["scenario"] == "add-sms-channel"
                and c["language"] == language
                and c["variant"] == variant
            )
            out[language][variant] = {
                "existing": cell["lines_changed_in_existing_files"],
                "new": cell["lines_added_in_new_files"],
            }
    return out


def render_sms(data, lang, mobile):
    copy = COPY[lang]
    split = sms_split(data)
    measured = data["methodology"]["measuredAt"]
    width = 420 if mobile else 760
    row_h = 30 if mobile else 34
    group_gap = 24 if mobile else 30
    top = 96
    height = top + len(LANGS) * (row_h * 2 + group_gap) + 78
    label_w = 0 if mobile else 96
    chart_x = 24 + label_w
    chart_w = width - chart_x - 116
    max_val = max(v["existing"] + v["new"] for per_lang in split.values() for v in per_lang.values())
    scale = chart_w / (max_val * 1.05)
    variant_labels = {"coupled": copy["coupled"], "solid": copy["solid"]}

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']
    parts.append(f'<rect width="{width}" height="{height}" fill="#ffffff"/>')
    parts.append(text(24, 34, copy["sms_title"], size=17 if not mobile else 14, weight=700))
    sub_key = "sms_sub_short" if mobile else "sms_sub"
    parts.append(text(24, 56, copy[sub_key].format(date=measured), size=12 if not mobile else 10.5, fill=MUTED))

    y = top
    for language in LANGS:
        if mobile:
            parts.append(text(24, y - 6, copy["languages"][language], size=12, weight=600))
        else:
            parts.append(text(24, y + row_h + 4, copy["languages"][language], size=13, weight=600))
        for i, variant in enumerate(["coupled", "solid"]):
            entry = split[language][variant]
            total = entry["existing"] + entry["new"]
            bar_y = y + i * row_h + (6 if mobile else 0)
            w_existing = max(entry["existing"] * scale, 0)
            w_new = max(entry["new"] * scale, 0)
            tag_x = chart_x if mobile else chart_x + 0
            if mobile:
                parts.append(text(chart_x, bar_y + 10, variant_labels[variant], size=10, fill=MUTED))
                seg_y = bar_y + 13
            else:
                parts.append(text(chart_x - 8, bar_y + row_h - 12, variant_labels[variant], size=10, fill=MUTED, anchor="end"))
                seg_y = bar_y + 5
            seg_h = row_h - 18 if mobile else row_h - 13
            if w_existing:
                parts.append(bar(tag_x, seg_y, w_existing, seg_h, AMBER))
            if w_new:
                parts.append(bar(tag_x + w_existing, seg_y, w_new, seg_h, BLUE))
            parts.append(text(tag_x + w_existing + w_new + 8, seg_y + seg_h - 4, f"{entry['existing']} + {entry['new']} = {total}", size=11))
        y += row_h * 2 + group_gap + (10 if mobile else 0)

    legend_y = y - 2
    parts.append(bar(24, legend_y - 10, 12, 12, AMBER))
    parts.append(text(42, legend_y, copy["sms_existing"], size=11, fill=MUTED))
    parts.append(bar(24, legend_y + 12, 12, 12, BLUE))
    parts.append(text(42, legend_y + 22, copy["sms_new"], size=11, fill=MUTED))
    parts.append(text(24, height - 12, copy["sms_source"], size=10, fill=MUTED))
    parts.append("</svg>")
    return "\n".join(p for p in parts if p)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = load()
    written = []
    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = "-mobile" if mobile else ""
            es = ".es" if lang == "es" else ""
            cost = OUT / f"solid-principles-guide-change-cost{suffix}{es}.svg"
            base = OUT / f"solid-principles-guide-abstraction-cost{suffix}{es}.svg"
            sms = OUT / f"solid-principles-guide-sms-cost-split{suffix}{es}.svg"
            cost.write_text(render_cost(data, lang, mobile), encoding="utf-8")
            base.write_text(render_baseline(data, lang, mobile), encoding="utf-8")
            sms.write_text(render_sms(data, lang, mobile), encoding="utf-8")
            written += [cost, base, sms]
    for path in written:
        print(f"wrote {path.name}")


if __name__ == "__main__":
    main()
