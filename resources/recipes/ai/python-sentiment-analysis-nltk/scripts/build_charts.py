"""Generate the benchmark and threshold-sweep SVGs from results/*.json.

Hand-rolled SVG (no matplotlib) so the design matches the site's evidence
graphics: white background, Inter font stack, measured-date subtitle.
Writes desktop, mobile, English and Spanish variants into results/.
"""

import json

from benchlib import RESULTS

FONT = "Inter,Arial"
INK = "#172033"
MUTED = "#5d6b82"
BLUE = "#175cd3"
RED = "#b42318"
GREEN = "#16803c"
GRAY = "#98a2b3"

LABELS = {
    "en": {
        "bench_title": "Preprocessing for bag-of-words destroys VADER's signal",
        "bench_title_mobile": "Bag-of-words cleaning destroys the signal",
        "bench_sub": "Accuracy (bar) and coverage (dot) · binary gold labels, threshold ±0.05 · measured {date}",
        "bench_sub_mobile": "Binary gold, threshold ±0.05 · measured {date}",
        "twitter": "twitter_samples (10,000 short social posts)",
        "movies": "movie_reviews (2,000 long documents)",
        "product": "product reviews (1,699 weakly labeled sentences)",
        "raw": "raw text",
        "prep": "preprocessed",
        "acc": "accuracy",
        "cov": "coverage",
        "sweep_title": "Picking the compound cutoff on validation data",
        "sweep_title_mobile": "Picking the compound cutoff on validation data",
        "sweep_sub": "twitter_samples validation split (2,500 rows), seed 42 · measured {date}",
        "sweep_sub_mobile": "Validation split (2,500 rows), seed 42 · {date}",
        "macro": "macro-F1",
        "default": "default ±0.05",
        "chosen": "chosen {t}",
        "threshold": "symmetric threshold",
        "spec_title": "26 hand-labeled probes on the compound scale",
        "spec_title_mobile": "26 hand-labeled probes on the compound scale",
        "spec_sub": "one behavior per probe, threshold ±0.05 · measured {date}",
        "spec_sub_mobile": "Threshold ±0.05 · measured {date}",
        "spec_correct": "correct",
        "spec_miss": "miss",
        "spec_zero": "exactly 0.0000 — coverage failures (#BAD, unicode emoji, crashing, does not last)",
        "spec_zero_mobile": "exactly 0.0000 — coverage failures",
        "spec_sarcasm": "sarcasm +0.62",
        "spec_sick": "“sick” -0.51",
        "spec_counts": "{correct} correct · {miss} misses",
        "len_title": "Length changes the problem, not the model",
        "len_title_mobile": "Length changes the problem, not the model",
        "len_sub": "accuracy bars, coverage dots, threshold ±0.05 · measured {date}",
        "len_sub_mobile": "Threshold ±0.05 · measured {date}",
        "len_tweets": "tweets by length — stable",
        "len_movies": "movie_reviews by scoring unit — sentence-averaging hurts",
        "len_doc": "whole document",
        "len_sent": "sentence average",
        "dist_title": "Where tweet compounds actually land",
        "dist_title_mobile": "Where tweet compounds actually land",
        "dist_sub": "histogram of 10,000 twitter_samples compounds, bin width 0.05 · measured {date}",
        "dist_sub_mobile": "10,000 tweets, bin width 0.05 · {date}",
        "dist_band": "default neutral band ±0.05 — only {share} of tweets",
        "dist_zero": "{share} exactly 0.0000 (no lexicon hit)",
        "dist_extreme": "{share} at |compound| ≥ 0.5",
        "dist_count": "tweets",
    },
    "es": {
        "bench_title": "El preprocessing de bag-of-words destruye la señal de VADER",
        "bench_title_mobile": "El preprocessing destruye la señal de VADER",
        "bench_sub": "Accuracy (barra) y cobertura (punto) · etiquetas binarias, umbral ±0,05 · medido el {date}",
        "bench_sub_mobile": "Etiquetas binarias, umbral ±0,05 · medido el {date}",
        "twitter": "twitter_samples (10.000 posts sociales cortos)",
        "movies": "movie_reviews (2.000 documentos largos)",
        "product": "reviews de producto (1.699 frases con etiqueta débil)",
        "raw": "texto crudo",
        "prep": "preprocesado",
        "acc": "accuracy",
        "cov": "cobertura",
        "sweep_title": "Elección del cutoff de compound con datos de validación",
        "sweep_title_mobile": "Elección del cutoff en validación",
        "sweep_sub": "split de validación de twitter_samples (2.500 filas), seed 42 · medido el {date}",
        "sweep_sub_mobile": "Split de validación (2.500 filas), seed 42 · {date}",
        "macro": "macro-F1",
        "default": "default ±0,05",
        "chosen": "elegido {t}",
        "threshold": "umbral simétrico",
        "spec_title": "26 probes etiquetados a mano en la escala de compound",
        "spec_title_mobile": "26 probes etiquetados en la escala de compound",
        "spec_sub": "un comportamiento por probe, umbral ±0,05 · medido el {date}",
        "spec_sub_mobile": "Umbral ±0,05 · medido el {date}",
        "spec_correct": "correcto",
        "spec_miss": "fallo",
        "spec_zero": "exactamente 0,0000 — fallos de cobertura (#BAD, emoji unicode, crashing, does not last)",
        "spec_zero_mobile": "exactamente 0,0000 — fallos de cobertura",
        "spec_sarcasm": "sarcasmo +0,62",
        "spec_sick": "“sick” -0,51",
        "spec_counts": "{correct} correctos · {miss} fallos",
        "len_title": "La longitud cambia el problema, no el modelo",
        "len_title_mobile": "La longitud cambia el problema, no el modelo",
        "len_sub": "barras de accuracy, puntos de cobertura, umbral ±0,05 · medido el {date}",
        "len_sub_mobile": "Umbral ±0,05 · medido el {date}",
        "len_tweets": "tweets por longitud — estable",
        "len_movies": "movie_reviews: promediar frases perjudica",
        "len_doc": "documento entero",
        "len_sent": "promedio de frases",
        "dist_title": "Dónde caen realmente los compounds de los tweets",
        "dist_title_mobile": "Dónde caen los compounds de los tweets",
        "dist_sub": "histograma de 10.000 compounds de twitter_samples, bin de 0,05 · medido el {date}",
        "dist_sub_mobile": "10.000 tweets, bin de 0,05 · {date}",
        "dist_band": "banda neutral default ±0,05 — solo el {share} de los tweets",
        "dist_zero": "{share} exactamente 0,0000 (sin acierto de léxico)",
        "dist_extreme": "{share} en |compound| ≥ 0,5",
        "dist_count": "tweets",
    },
}


def fmtnum(value, lang, digits=2):
    s = f"{value:.{digits}f}"
    return s.replace(".", ",") if lang == "es" else s


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, content, size=12, fill=INK, weight=None, anchor=None, family=FONT):
    attrs = f'x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{fill}"'
    if weight:
        attrs += f' font-weight="{weight}"'
    if anchor:
        attrs += f' text-anchor="{anchor}"'
    return f"<text {attrs}>{esc(str(content))}</text>"


def benchmark_chart(lang, mobile):
    data = json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8"))
    labels = LABELS[lang]
    bench = data["benchmark"]
    rows = []
    for key, label_key in (("twitter_samples", "twitter"), ("movie_reviews", "movies"), ("product_reviews_weak", "product")):
        for config, config_key in (("raw", "raw"), ("preprocessed", "prep")):
            result = bench[key][config]
            rows.append(
                {
                    "group": labels[label_key],
                    "config": labels[config_key],
                    "accuracy": result["accuracy"],
                    "coverage": result["coverage"],
                    "color": BLUE if config == "raw" else RED,
                }
            )

    if mobile:
        width, height = 430, 450
        bar_x, bar_max_w = 20, 250
        row_h, group_gap = 56, 30
        label_size = 11
    else:
        width, height = 820, 430
        bar_x, bar_max_w = 330, 380
        row_h, group_gap = 44, 22
        label_size = 12

    top = 96
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(labels["bench_title"])}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(20, 30, labels["bench_title_mobile" if mobile else "bench_title"], 15 if mobile else 19, weight=700),
        text(20, 52, labels["bench_sub_mobile" if mobile else "bench_sub"].format(date=data["date"]), 10 if mobile else 11, fill=MUTED),
    ]
    legend_y = 74
    parts.append(f'<rect x="20" y="{legend_y - 9}" width="22" height="10" rx="2" fill="{BLUE}"/>')
    parts.append(text(48, legend_y, f'{labels["acc"]} — {labels["raw"]}', 10, fill=MUTED))
    lx = 48 + (130 if mobile else 150)
    parts.append(f'<rect x="{lx}" y="{legend_y - 9}" width="22" height="10" rx="2" fill="{RED}"/>')
    parts.append(text(lx + 28, legend_y, f'{labels["acc"]} — {labels["prep"]}', 10, fill=MUTED))
    lx2 = lx + (150 if mobile else 170)
    parts.append(f'<circle cx="{lx2 + 5}" cy="{legend_y - 4}" r="4.5" fill="{INK}"/>')
    parts.append(text(lx2 + 15, legend_y, labels["cov"], 10, fill=MUTED))

    y = top
    last_group = None
    for row in rows:
        if row["group"] != last_group:
            if last_group is not None:
                y += group_gap
            parts.append(text(20, y + 4, row["group"], label_size, weight=600, fill="#24314a"))
            y += 18 if mobile else 20
            last_group = row["group"]
        acc_w = max(2, round(row["accuracy"] * bar_max_w))
        cov_x = bar_x + round(row["coverage"] * bar_max_w)
        cy = y + row_h / 2 - 8
        if mobile:
            parts.append(text(32, y + 10, row["config"], 10, fill=MUTED))
            y += 12
            cy = y + 9
        else:
            parts.append(text(bar_x - 10, cy + 9, row["config"], 11, fill=MUTED, anchor="end"))
        parts.append(f'<rect x="{bar_x}" y="{cy}" width="{acc_w}" height="18" rx="3" fill="{row["color"]}" opacity="0.92"/>')
        value = fmtnum(row["accuracy"], lang)
        parts.append(text(bar_x + acc_w + 8, cy + 13, value, 11, weight=700, fill=row["color"]))
        parts.append(f'<circle cx="{cov_x}" cy="{cy + 9}" r="4.5" fill="{INK}"/>')
        if mobile:
            y += 26
        else:
            y += row_h - 14
    parts.append("</svg>")
    return "".join(parts), width, height


def sweep_chart(lang, mobile):
    data = json.loads((RESULTS / "threshold-sweep.json").read_text(encoding="utf-8"))
    labels = LABELS[lang]
    curve = data["validation_curve"]
    chosen = data["chosen_threshold"]

    if mobile:
        width, height = 430, 520
        left, right, top_c, bottom = 52, 20, 128, 70
    else:
        width, height = 820, 410
        left, right, top_c, bottom = 70, 30, 118, 60
    plot_w = width - left - right
    plot_h = height - top_c - bottom

    def xy(threshold, value):
        x = left + (threshold / 0.5) * plot_w
        y = top_c + (1 - value) * plot_h
        return round(x, 1), round(y, 1)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(labels["sweep_title"])}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(20, 30, labels["sweep_title_mobile" if mobile else "sweep_title"], 15 if mobile else 19, weight=700),
        text(20, 52, labels["sweep_sub_mobile" if mobile else "sweep_sub"].format(date=data["date"]), 10 if mobile else 11, fill=MUTED),
    ]
    legend_y = 76
    parts.append(f'<line x1="20" y1="{legend_y - 4}" x2="44" y2="{legend_y - 4}" stroke="{BLUE}" stroke-width="2.5"/>')
    parts.append(text(50, legend_y, labels["macro"], 10, fill=MUTED))
    parts.append(f'<line x1="130" y1="{legend_y - 4}" x2="154" y2="{legend_y - 4}" stroke="{GREEN}" stroke-width="2.5"/>')
    parts.append(text(160, legend_y, labels["cov"], 10, fill=MUTED))

    # gridlines and axis labels
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        x, _ = xy(frac * 0.5, 0)
        parts.append(f'<line x1="{x}" y1="{top_c}" x2="{x}" y2="{top_c + plot_h}" stroke="#e4e9f0"/>')
        parts.append(text(x, top_c + plot_h + 18, fmtnum(frac * 0.5, lang), 10, fill=MUTED, anchor="middle"))
    for val in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        _, y = xy(0, val)
        parts.append(f'<line x1="{left}" y1="{y}" x2="{left + plot_w}" y2="{y}" stroke="#eef1f6"/>')
        parts.append(text(left - 8, y + 4, fmtnum(val, lang, 1), 10, fill=MUTED, anchor="end"))
    parts.append(text(left + plot_w / 2, top_c + plot_h + 40, labels["threshold"], 10, fill=MUTED, anchor="middle"))

    def polyline(key, color):
        points = " ".join(f"{xy(row['threshold'], row[key])[0]},{xy(row['threshold'], row[key])[1]}" for row in curve)
        return f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>'

    parts.append(polyline("coverage", GREEN))
    parts.append(polyline("macro_f1", BLUE))

    for marker, color, label in ((0.05, GRAY, labels["default"]), (chosen, RED, labels["chosen"].format(t=fmtnum(chosen, lang)))):
        x, _ = xy(marker, 0)
        parts.append(f'<line x1="{x}" y1="{top_c}" x2="{x}" y2="{top_c + plot_h}" stroke="{color}" stroke-width="1.6" stroke-dasharray="5,4"/>')
        parts.append(text(x, top_c - 8, label, 10, fill=color, anchor="middle"))

    parts.append("</svg>")
    return "".join(parts), width, height


def main():
    outputs = {}
    for lang in ("en", "es"):
        suffix = "" if lang == "en" else ".es"
        for mobile in (False, True):
            mob = "-mobile" if mobile else ""
            svg, w, h = benchmark_chart(lang, mobile)
            name = f"vader-benchmark-matrix{mob}{suffix}.svg"
            (RESULTS / name).write_text(svg, encoding="utf-8")
            outputs[name] = (w, h)
            svg, w, h = sweep_chart(lang, mobile)
            name = f"vader-threshold-sweep{mob}{suffix}.svg"
            (RESULTS / name).write_text(svg, encoding="utf-8")
            outputs[name] = (w, h)
            from charts_extra import distribution_chart, length_chart, spectrum_chart

            date = json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8"))["date"]
            for func, base in ((spectrum_chart, "vader-probe-spectrum"), (length_chart, "vader-length-experiment"), (distribution_chart, "vader-compound-distribution")):
                svg, w, h = func(lang, mobile, date)
                name = f"{base}{mob}{suffix}.svg"
                (RESULTS / name).write_text(svg, encoding="utf-8")
                outputs[name] = (w, h)
    for name, size in sorted(outputs.items()):
        print(name, size)


if __name__ == "__main__":
    main()
