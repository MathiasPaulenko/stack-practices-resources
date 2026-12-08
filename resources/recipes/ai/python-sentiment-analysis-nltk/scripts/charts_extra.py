"""Additional evidence charts: probe spectrum, length experiment, distribution.

Same hand-rolled SVG style as build_charts.py; imported there so all
variants (desktop/mobile, EN/ES) are generated in one run.
"""

import csv as csvmod
import json

from benchlib import RESULTS
from build_charts import BLUE, GRAY, GREEN, INK, LABELS, MUTED, RED, esc, fmtnum, text


def spectrum_chart(lang, mobile, date):
    """Strip chart of the 26 failure-atlas probes on the compound scale."""
    labels = LABELS[lang]
    probes = []
    with open(RESULTS / "failure-atlas.csv", encoding="utf-8") as fh:
        for row in csvmod.DictReader(fh):
            probes.append({
                "compound": float(row["compound"]),
                "correct": row["correct"] == "True",
                "text": row["text"],
            })

    width = 430 if mobile else 820
    left, right = 30, 30
    plot_w = width - left - right
    top_c = 100
    lane_h = 15
    dot_r = 5.5

    def x_of(compound):
        return left + ((compound + 1.0) / 2.0) * plot_w

    lanes = []
    placed = []
    for probe in sorted(probes, key=lambda r: r["compound"]):
        x = x_of(probe["compound"])
        for lane_idx, last_x in enumerate(lanes):
            if x - last_x >= 2 * dot_r + 3:
                lanes[lane_idx] = x
                placed.append((probe, x, lane_idx))
                break
        else:
            lanes.append(x)
            placed.append((probe, x, len(lanes) - 1))
    n_lanes = len(lanes)
    lane_top = top_c + 24

    correct = sum(1 for pr in probes if pr["correct"])
    miss = len(probes) - correct

    plot_h = n_lanes * lane_h + 30
    zero_x = x_of(0.0)
    band_l = x_of(-0.05)
    band_r = x_of(0.05)
    ann_y = top_c + plot_h + 44
    total_h = ann_y + 40

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{total_h}" viewBox="0 0 {width} {total_h}" role="img" aria-label="{esc(labels["spec_title"])}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(20, 30, labels["spec_title"], 16 if mobile else 19, weight=700),
        text(20, 52, labels["spec_sub_mobile" if mobile else "spec_sub"].format(date=date), 10 if mobile else 11, fill=MUTED),
    ]
    legend_y = 76
    parts.append(f'<circle cx="26" cy="{legend_y - 4}" r="5" fill="{GREEN}"/>')
    parts.append(text(36, legend_y, labels["spec_correct"], 10, fill=MUTED))
    parts.append(f'<circle cx="110" cy="{legend_y - 4}" r="5" fill="{RED}"/>')
    parts.append(text(120, legend_y, labels["spec_miss"], 10, fill=MUTED))
    parts.append(text(width - 20, legend_y, labels["spec_counts"].format(correct=correct, miss=miss), 10, fill=MUTED, anchor="end"))

    parts.append(f'<rect x="{round(band_l, 1)}" y="{top_c}" width="{round(band_r - band_l, 1)}" height="{plot_h}" fill="#f2f4f7"/>')
    for val in (-1.0, -0.5, 0.0, 0.5, 1.0):
        x = x_of(val)
        parts.append(f'<line x1="{round(x, 1)}" y1="{top_c}" x2="{round(x, 1)}" y2="{top_c + plot_h}" stroke="#e4e9f0"/>')
        lbl = fmtnum(val, lang, 1) if val != 0 else "0"
        parts.append(text(round(x, 1), top_c + plot_h + 18, lbl, 10, fill=MUTED, anchor="middle"))
    parts.append(f'<line x1="{round(zero_x, 1)}" y1="{top_c}" x2="{round(zero_x, 1)}" y2="{top_c + plot_h}" stroke="{GRAY}" stroke-width="1.6"/>')

    for probe, x, lane_idx in placed:
        cy = lane_top + lane_idx * lane_h
        color = GREEN if probe["correct"] else RED
        parts.append(f'<circle cx="{round(x, 1)}" cy="{cy}" r="{dot_r}" fill="{color}" opacity="0.9"/>')

    zero_label = labels["spec_zero_mobile" if mobile else "spec_zero"]
    parts.append(text(round(zero_x, 1), ann_y, zero_label, 10 if mobile else 11, fill=RED, anchor="middle"))
    sar_x = x_of(0.6249)
    sick_x = x_of(-0.5106)
    parts.append(text(round(sar_x, 1), lane_top - 12, labels["spec_sarcasm"], 10 if mobile else 11, fill=RED, anchor="middle"))
    parts.append(text(round(sick_x, 1), ann_y + 20, labels["spec_sick"], 10 if mobile else 11, fill=RED, anchor="middle"))
    parts.append(f'<line x1="{round(sick_x, 1)}" y1="{ann_y + 6}" x2="{round(sick_x, 1)}" y2="{ann_y + 14}" stroke="{RED}" stroke-width="1"/>')
    parts.append("</svg>")
    return "".join(parts), width, total_h


def length_chart(lang, mobile, date):
    """Two panels: tweet accuracy by length bucket; movie doc vs sentence-mean."""
    data = json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8"))
    labels = LABELS[lang]
    buckets = data["twitter_length_buckets"]
    longdoc = data["long_document"]

    width = 430 if mobile else 820
    panel_gap = 40
    if mobile:
        height = 620
        pw = width - 60
        panel_x = [30, 30]
        panel_y = [100, 360]
    else:
        height = 340
        pw = (width - 60 - panel_gap) / 2
        panel_x = [30, 30 + pw + panel_gap]
        panel_y = [100, 100]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(labels["len_title"])}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(20, 30, labels["len_title"], 16 if mobile else 19, weight=700),
        text(20, 52, labels["len_sub_mobile" if mobile else "len_sub"].format(date=date), 10 if mobile else 11, fill=MUTED),
    ]
    legend_y = 76
    parts.append(f'<rect x="20" y="{legend_y - 9}" width="22" height="10" rx="2" fill="{BLUE}"/>')
    parts.append(text(48, legend_y, labels["acc"], 10, fill=MUTED))
    parts.append(f'<circle cx="110" cy="{legend_y - 4}" r="4.5" fill="{INK}"/>')
    parts.append(text(120, legend_y, labels["cov"], 10, fill=MUTED))

    bar_max = pw - 110
    row_h = 44 if mobile else 40
    px, py = panel_x[0], panel_y[0]
    parts.append(text(px, py - 8, labels["len_tweets"], 12 if mobile else 13, weight=600, fill="#24314a"))
    y = py + 14
    for bucket, res in buckets.items():
        acc_w = max(2, round(res["accuracy"] * bar_max))
        parts.append(text(px, y + 13, bucket, 10 if mobile else 11, fill=MUTED))
        parts.append(f'<rect x="{px + 80}" y="{y}" width="{acc_w}" height="18" rx="3" fill="{BLUE}" opacity="0.92"/>')
        parts.append(text(px + 80 + acc_w + 8, y + 13, fmtnum(res["accuracy"], lang), 11, weight=700, fill=BLUE))
        cov_x = px + 80 + round(res["coverage"] * bar_max)
        parts.append(f'<circle cx="{cov_x}" cy="{y + 9}" r="4.5" fill="{INK}"/>')
        y += row_h

    px, py = panel_x[1], panel_y[1]
    parts.append(text(px, py - 8, labels["len_movies"], 12 if mobile else 13, weight=600, fill="#24314a"))
    y = py + 14
    for key, label_key, color in (("document", "len_doc", BLUE), ("sentence-mean", "len_sent", RED)):
        res = longdoc[key]
        acc_w = max(2, round(res["accuracy"] * bar_max))
        parts.append(text(px, y + 13, labels[label_key], 10 if mobile else 11, fill=MUTED))
        parts.append(f'<rect x="{px + 80}" y="{y}" width="{acc_w}" height="18" rx="3" fill="{color}" opacity="0.92"/>')
        parts.append(text(px + 80 + acc_w + 8, y + 13, fmtnum(res["accuracy"], lang), 11, weight=700, fill=color))
        cov_x = px + 80 + round(res["coverage"] * bar_max)
        parts.append(f'<circle cx="{cov_x}" cy="{y + 9}" r="4.5" fill="{INK}"/>')
        y += row_h
    parts.append("</svg>")
    return "".join(parts), width, height


def distribution_chart(lang, mobile, date):
    """Histogram of the 10,000 twitter compound scores."""
    data = json.loads((RESULTS / "score-distribution.json").read_text(encoding="utf-8"))
    labels = LABELS[lang]
    hist = data["histogram"]
    n_bins = len(hist)
    width = 430 if mobile else 820
    height = 430 if mobile else 360
    left, right, top_c, bottom = 56 if mobile else 70, 24, 100, 66
    plot_w = width - left - right
    plot_h = height - top_c - bottom - 30
    peak = max(hist)

    def x_of(compound):
        return left + ((compound + 1.0) / 2.0) * plot_w

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(labels["dist_title"])}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(20, 30, labels["dist_title"], 16 if mobile else 19, weight=700),
        text(20, 52, labels["dist_sub_mobile" if mobile else "dist_sub"].format(date=data["date"]), 10 if mobile else 11, fill=MUTED),
    ]
    band_l, band_r = x_of(-0.05), x_of(0.05)
    parts.append(f'<rect x="{round(band_l, 1)}" y="{top_c}" width="{round(band_r - band_l, 1)}" height="{plot_h}" fill="#fef3f2"/>')
    for val in (-1.0, -0.5, 0.0, 0.5, 1.0):
        x = x_of(val)
        parts.append(f'<line x1="{round(x, 1)}" y1="{top_c}" x2="{round(x, 1)}" y2="{top_c + plot_h}" stroke="#e4e9f0"/>')
        lbl = fmtnum(val, lang, 1) if val != 0 else "0"
        parts.append(text(round(x, 1), top_c + plot_h + 18, lbl, 10, fill=MUTED, anchor="middle"))
    bw = plot_w / n_bins
    for i, count in enumerate(hist):
        if count == 0:
            continue
        compound_center = -1.0 + (i + 0.5) * 0.05
        inside = abs(compound_center) < 0.05
        bh = (count / peak) * (plot_h - 10)
        color = RED if inside else BLUE
        parts.append(f'<rect x="{round(left + i * bw + 0.5, 1)}" y="{round(top_c + plot_h - bh, 1)}" width="{round(bw - 1, 1)}" height="{round(bh, 1)}" fill="{color}" opacity="0.9"/>')

    def pct(share):
        return fmtnum(share * 100, lang, 1) + "%"

    zero_x = x_of(0.0)
    parts.append(text(round(zero_x, 1), top_c - 8, labels["dist_zero"].format(share=pct(data["share_exactly_zero"])), 10 if mobile else 11, fill=RED, anchor="middle"))
    band_cx = (band_l + band_r) / 2
    parts.append(text(round(band_cx, 1), top_c + plot_h + 38, labels["dist_band"].format(share=pct(data["share_inside_default_band_0.05"])), 10 if mobile else 11, fill=MUTED, anchor="middle"))
    parts.append(text(left + 8, top_c + 16, labels["dist_extreme"].format(share=pct(data["share_extreme_abs_gte_0.5"])), 10 if mobile else 11, fill=BLUE))
    parts.append(text(width / 2, height - 8, labels["dist_count"], 10, fill=MUTED, anchor="middle"))
    parts.append("</svg>")
    return "".join(parts), width, height
