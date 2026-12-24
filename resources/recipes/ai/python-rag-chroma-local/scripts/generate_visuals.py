"""Generate bilingual SVG evidence visuals from measured CSV artifacts."""

from __future__ import annotations

import csv
import re
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
RETRIEVAL = ROOT / "artifacts" / "retrieval" / "retrieval-summary.csv"
SCALING = ROOT / "artifacts" / "scaling" / "scaling-summary.csv"
RERANKER = ROOT / "artifacts" / "reranker" / "reranker-summary.csv"
RERANKER_SHIFT = ROOT / "artifacts" / "reranker" / "reranker-shift-summary.csv"
GENERATION_LATENCY = ROOT / "artifacts" / "generation" / "generation-latency-per-query.csv"
OUTPUT = ROOT / "artifacts" / "visuals"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.edgecolor": "#cbd5e1",
        "axes.labelcolor": "#334155",
        "axes.titlecolor": "#0f172a",
        "xtick.color": "#475569",
        "ytick.color": "#475569",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    }
)

LABELS = {
    "en": {
        "heat_title": "Target-language hit@5: chunking × embedding model",
        "heat_subtitle": "30 labeled queries · mixed EN/ES corpus · target_hit@5, measured locally",
        "model_minilm": "MiniLM-L6\n384 dims",
        "model_bge": "bge-m3\n1024 dims",
        "source_retrieval": "Source: artifacts/retrieval/retrieval-summary.csv · scripts/evaluate_retrieval.py",
        "scaling_title": "ChromaDB local scaling: memory rises, query p95 stays near 1 ms",
        "memory": "RSS delta after insert (MiB)",
        "latency": "Query p95 latency (ms)",
        "vectors": "vectors in collection",
        "source_scaling": "Source: artifacts/scaling/scaling-summary.csv · fresh process per point · MiniLM-shaped 384-d vectors",
        "rerank_title": "Reranking buys recall only when the first-stage model is weak",
        "rerank_subtitle": "800/100-character chunks · mean total query latency vs target-language hit@5",
        "rerank_x": "mean total query latency (ms, log scale)",
        "rerank_y": "target-language hit@5",
        "vector_mode": "vector only",
        "rerank_mode": "+ cross-encoder",
        "source_rerank": "Source: artifacts/reranker/reranker-summary.csv · 20 candidates reranked per query",
        "shift_title": "Reranking rescues two MiniLM misses but reshuffles correct hits",
        "shift_subtitle": "30 gold queries per model · target-language rank before → after cross-encoder",
        "shift_x": "queries (out of 30)",
        "rescued": "rescued",
        "rank_up": "rank improved",
        "unchanged": "unchanged",
        "rank_down": "rank demoted",
        "still_missed": "still missed",
        "lost": "lost",
        "source_shift": "Source: artifacts/reranker/reranker-rank-shift.csv · scripts/analyze_reranker_shift.py",
        "generation_title": "Generation dominates warm local RAG latency",
        "generation_subtitle": "30 gold queries · bge-m3 retrieval + qwen2.5:0.5b on RTX 5070 Ti · 256-token cap",
        "generation_x": "milliseconds (log scale)",
        "stage_retrieval": "retrieval\nembed + Chroma",
        "stage_prompt": "prompt\nprocessing",
        "stage_output": "output\ndecoding",
        "stage_end_to_end": "end-to-end",
        "cold_probe": "cold q001: {value:.2f} s",
        "source_generation": "Source: artifacts/generation/generation-latency-per-query.csv · scripts/benchmark_generation_latency.py",
    },
    "es": {
        "heat_title": "hit@5 al idioma objetivo: chunking × modelo de embeddings",
        "heat_subtitle": "30 queries etiquetadas · corpus mixto EN/ES · target_hit@5, medido en local",
        "model_minilm": "MiniLM-L6\n384 dims",
        "model_bge": "bge-m3\n1024 dims",
        "source_retrieval": "Fuente: artifacts/retrieval/retrieval-summary.csv · scripts/evaluate_retrieval.py",
        "scaling_title": "Escalado local de ChromaDB: la memoria sube y el p95 queda cerca de 1 ms",
        "memory": "Incremento RSS tras insertar (MiB)",
        "latency": "Latencia p95 de query (ms)",
        "vectors": "vectores en la colección",
        "source_scaling": "Fuente: artifacts/scaling/scaling-summary.csv · proceso nuevo por punto · vectores 384-d tipo MiniLM",
        "rerank_title": "El reranking compra recall solo cuando el modelo inicial es débil",
        "rerank_subtitle": "Chunks de 800/100 caracteres · latencia total media vs hit@5 al idioma objetivo",
        "rerank_x": "latencia total media de query (ms, escala log)",
        "rerank_y": "hit@5 al idioma objetivo",
        "vector_mode": "solo vectorial",
        "rerank_mode": "+ cross-encoder",
        "source_rerank": "Fuente: artifacts/reranker/reranker-summary.csv · 20 candidatos rerankeados por query",
        "shift_title": "El reranking rescata dos fallos de MiniLM pero reordena aciertos",
        "shift_subtitle": "30 queries gold por modelo · rank al idioma objetivo antes → después del cross-encoder",
        "shift_x": "queries (de 30)",
        "rescued": "rescatada",
        "rank_up": "mejoró posición",
        "unchanged": "igual",
        "rank_down": "empeoró posición",
        "still_missed": "siguió fuera",
        "lost": "perdió hit",
        "source_shift": "Fuente: artifacts/reranker/reranker-rank-shift.csv · scripts/analyze_reranker_shift.py",
        "generation_title": "La generación domina la latencia en caliente del RAG local",
        "generation_subtitle": "30 queries gold · retrieval con bge-m3 + qwen2.5:0.5b en RTX 5070 Ti · límite de 256 tokens",
        "generation_x": "milisegundos (escala log)",
        "stage_retrieval": "retrieval\nembedding + Chroma",
        "stage_prompt": "procesamiento\ndel prompt",
        "stage_output": "decodificación\nde salida",
        "stage_end_to_end": "end-to-end",
        "cold_probe": "q001 en frío: {value:.2f} s",
        "source_generation": "Fuente: artifacts/generation/generation-latency-per-query.csv · scripts/benchmark_generation_latency.py",
    },
}

MODEL_LABEL_KEYS = {
    "sentence-transformers/all-MiniLM-L6-v2": "model_minilm",
    "BAAI/bge-m3": "model_bge",
}
MODEL_ORDER = list(MODEL_LABEL_KEYS)
CONFIG_ORDER = ["c300-o0", "c300-o60", "c500-o100", "c800-o100"]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def mobile_title(text: str, width: int) -> str:
    return textwrap.fill(text, width=width)


def stabilize_generated_ids(path: Path) -> None:
    svg = path.read_text(encoding="utf-8")
    generated_ids = []
    for match in re.finditer(r'id="((?:[mp]|image)[0-9a-f]{8,12})"', svg):
        if match.group(1) not in generated_ids:
            generated_ids.append(match.group(1))
    for index, old_id in enumerate(generated_ids):
        new_id = f"spv{index:03d}"
        svg = svg.replace(f'id="{old_id}"', f'id="{new_id}"').replace(f"#{old_id}", f"#{new_id}")
    svg = "\n".join(line.rstrip() for line in svg.splitlines()) + "\n"
    path.write_text(svg, encoding="utf-8")


def save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="svg", metadata={"Date": None})
    plt.close(fig)
    stabilize_generated_ids(path)


def heatmap(lang: str, mobile: bool) -> None:
    rows = read_csv(RETRIEVAL)
    matrix = np.zeros((len(CONFIG_ORDER), len(MODEL_ORDER)))
    for row in rows:
        if row["embedding_model"] in MODEL_ORDER and row["config_id"] in CONFIG_ORDER:
            matrix[CONFIG_ORDER.index(row["config_id"]), MODEL_ORDER.index(row["embedding_model"])] = float(row["target_hit5"])

    width, height = (4.8, 5.8) if mobile else (8.0, 4.2)
    fig, ax = plt.subplots(figsize=(width, height))
    image = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(MODEL_ORDER)))
    ax.set_xticklabels([LABELS[lang][MODEL_LABEL_KEYS[model]] for model in MODEL_ORDER])
    ax.set_yticks(range(len(CONFIG_ORDER)))
    ax.set_yticklabels(CONFIG_ORDER)
    ax.set_xlabel("")
    label_size = 12.5 if mobile else 9
    ax.set_ylabel("chunk size / overlap" if lang == "en" else "tamaño de chunk / solape", fontsize=label_size)
    heat_title = mobile_title(LABELS[lang]["heat_title"], 28) if mobile else LABELS[lang]["heat_title"]
    ax.set_title(heat_title, loc="left", fontsize=12, fontweight="bold", pad=20)
    fig.text(0.01, 0.955, LABELS[lang]["heat_subtitle"], color="#64748b", fontsize=8.5)

    for y in range(matrix.shape[0]):
        for x in range(matrix.shape[1]):
            value = matrix[y, x]
            ax.text(
                x,
                y,
                f"{value:.0%}",
                ha="center",
                va="center",
                color="white" if value > 0.62 else "#0f172a",
                fontweight="bold",
                fontsize=13 if mobile else 9,
            )

    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0, labelsize=label_size)
    colorbar = fig.colorbar(image, ax=ax, fraction=0.035, pad=0.03, format=lambda value, _: f"{value:.0%}")
    colorbar.ax.tick_params(labelsize=label_size)
    fig.tight_layout(rect=(0, 0.07, 1, 0.88))
    fig.text(0.01, 0.01, LABELS[lang]["source_retrieval"], color="#64748b", fontsize=7)
    suffix = "-mobile" if mobile else ""
    save(fig, OUTPUT / f"rag-retrieval-heatmap{suffix}.{lang}.svg")


def scaling(lang: str, mobile: bool) -> None:
    rows = sorted(read_csv(SCALING), key=lambda row: int(row["vectors"]))
    x = [int(row["vectors"]) for row in rows]
    memory = [float(row["rss_delta_after_add_mib"]) for row in rows]
    p95 = [float(row["query_p95_ms"]) for row in rows]

    if mobile:
        fig, axes = plt.subplots(2, 1, figsize=(4.8, 7.1), sharex=True)
    else:
        fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.9))
    label_size = 12 if mobile else 9
    scaling_title = mobile_title(LABELS[lang]["scaling_title"], 40) if mobile else LABELS[lang]["scaling_title"]
    fig.suptitle(scaling_title, x=0.02, ha="left", fontsize=12, fontweight="bold")

    memory_label = LABELS[lang]["memory"] if not mobile else ("RSS delta (MiB)" if lang == "en" else "RSS (MiB)")
    latency_label = LABELS[lang]["latency"] if not mobile else ("p95 latency (ms)" if lang == "en" else "p95 (ms)")
    axes[0].plot(x, memory, marker="o", color="#2563eb", linewidth=2)
    axes[0].set_ylabel(memory_label, fontsize=label_size)
    axes[0].set_xscale("log")
    axes[0].grid(True, alpha=0.25)

    axes[1].plot(x, p95, marker="o", color="#d97706", linewidth=2)
    axes[1].set_ylabel(latency_label, fontsize=label_size)
    axes[1].set_xscale("log")
    axes[1].grid(True, alpha=0.25)

    for axis in axes:
        axis.tick_params(axis="x", rotation=25 if not mobile else 35, labelsize=label_size)
        axis.tick_params(axis="y", labelsize=label_size)
    axes[-1].set_xlabel(LABELS[lang]["vectors"], fontsize=label_size)
    if not mobile:
        axes[0].set_xlabel(LABELS[lang]["vectors"], fontsize=label_size)
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    source_scaling = textwrap.fill(LABELS[lang]["source_scaling"], width=72) if mobile else LABELS[lang]["source_scaling"]
    fig.text(0.01, 0.01, source_scaling, color="#64748b", fontsize=7, va="bottom")
    suffix = "-mobile" if mobile else ""
    save(fig, OUTPUT / f"rag-chroma-scaling{suffix}.{lang}.svg")


def reranker_tradeoff(lang: str, mobile: bool) -> None:
    rows = read_csv(RERANKER)
    width, height = (4.8, 6.0) if mobile else (8.0, 4.3)
    fig, ax = plt.subplots(figsize=(width, height))
    colors = {
        "sentence-transformers/all-MiniLM-L6-v2": "#2563eb",
        "BAAI/bge-m3": "#d97706",
    }
    model_short = {
        "sentence-transformers/all-MiniLM-L6-v2": "MiniLM-L6",
        "BAAI/bge-m3": "bge-m3",
    }

    for model in MODEL_ORDER:
        model_rows = [row for row in rows if row["embedding_model"] == model]
        vector = next(row for row in model_rows if row["mode"] == "vector")
        reranked = next(row for row in model_rows if row["mode"] == "vector+cross-encoder")
        points = [vector, reranked]
        x = [float(row["total_mean_ms"]) for row in points]
        y = [float(row["target_hit5"]) for row in points]
        ax.plot(x, y, color=colors[model], alpha=0.45, linewidth=1.6)
        ax.scatter(x, y, s=54, color=colors[model], label=model_short[model])
        for row, mode_key in zip(points, ("vector_mode", "rerank_mode")):
            ax.annotate(
                LABELS[lang][mode_key],
                (float(row["total_mean_ms"]), float(row["target_hit5"])),
                textcoords="offset points",
                xytext=(6, -11 if mode_key == "rerank_mode" else 7),
                fontsize=7.5 if not mobile else 11,
                color="#475569",
            )

    ax.set_xscale("log")
    ax.set_ylim(0.78, 1.03)
    ax.set_yticks([0.8, 0.9, 1.0])
    ax.set_yticklabels(["80%", "90%", "100%"])
    label_size = 12 if mobile else 9
    ax.set_xlabel(LABELS[lang]["rerank_x"], fontsize=label_size)
    ax.set_ylabel(LABELS[lang]["rerank_y"], fontsize=label_size)
    ax.tick_params(labelsize=label_size)
    rerank_title = mobile_title(LABELS[lang]["rerank_title"], 34) if mobile else LABELS[lang]["rerank_title"]
    ax.set_title(rerank_title, loc="left", fontsize=12, fontweight="bold", pad=20)
    fig.text(0.01, 0.955, LABELS[lang]["rerank_subtitle"], color="#64748b", fontsize=8.5)
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, loc="lower right", fontsize=11 if mobile else 9)
    fig.tight_layout(rect=(0, 0.05, 1, 0.91))
    fig.text(0.01, 0.01, LABELS[lang]["source_rerank"], color="#64748b", fontsize=7)
    suffix = "-mobile" if mobile else ""
    save(fig, OUTPUT / f"rag-reranker-tradeoff{suffix}.{lang}.svg")


def localized_seconds(template: str, value_ms: float, lang: str) -> str:
    text = template.format(value=value_ms / 1000)
    return text.replace(".", ",") if lang == "es" else text


def reranker_shift(lang: str, mobile: bool) -> None:
    rows = read_csv(RERANKER_SHIFT)
    categories = [
        ("rescued_into_top5", "rescued", "#16a34a"),
        ("improved_within_top5", "rank_up", "#86efac"),
        ("unchanged", "unchanged", "#cbd5e1"),
        ("demoted_within_top5", "rank_down", "#f59e0b"),
        ("still_missed", "still_missed", "#64748b"),
        ("lost_from_top5", "lost", "#dc2626"),
    ]
    model_order = ["sentence-transformers/all-MiniLM-L6-v2", "BAAI/bge-m3"]
    model_labels = {
        "sentence-transformers/all-MiniLM-L6-v2": "MiniLM-L6",
        "BAAI/bge-m3": "bge-m3",
    }
    width, height = (4.8, 4.4) if mobile else (8.0, 2.9)
    fig, ax = plt.subplots(figsize=(width, height))
    y_positions = list(range(len(model_order)))

    for y, model in zip(y_positions, model_order):
        row = next(item for item in rows if item["embedding_model"] == model)
        left = 0.0
        for field, _label_key, color in categories:
            value = int(row[field])
            if value:
                ax.barh(y, value, left=left, height=0.48, color=color, edgecolor="white", linewidth=0.7)
                if value >= 2:
                    ax.text(
                        left + value / 2,
                        y,
                        str(value),
                        ha="center",
                        va="center",
                        color="white" if color in {"#16a34a", "#64748b", "#dc2626"} else "#0f172a",
                        fontsize=11 if mobile else 8.5,
                        fontweight="bold",
                    )
            left += value

    ax.set_yticks(y_positions)
    ax.set_yticklabels([model_labels[model] for model in model_order])
    ax.set_xlim(0, 30)
    ax.set_xticks([0, 10, 20, 30])
    label_size = 12 if mobile else 9
    ax.tick_params(labelsize=label_size)
    ax.grid(axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)

    visible = [
        (field, label_key, color)
        for field, label_key, color in categories
        if any(int(row[field]) for row in rows)
    ]
    ax.legend(
        [Patch(color=color) for _field, _label_key, color in visible],
        [LABELS[lang][label_key] for _field, label_key, _color in visible],
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22 if mobile else -0.28),
        ncols=2 if mobile else 3,
        fontsize=10 if mobile else 8,
    )
    shift_title = mobile_title(LABELS[lang]["shift_title"], 31) if mobile else LABELS[lang]["shift_title"]
    ax.set_title(shift_title, loc="left", fontsize=12, fontweight="bold", pad=20)
    shift_subtitle = mobile_title(LABELS[lang]["shift_subtitle"], 48) if mobile else LABELS[lang]["shift_subtitle"]
    fig.text(0.01, 0.96 if mobile else 0.955, shift_subtitle, color="#64748b", fontsize=7.8 if mobile else 8.2)
    fig.tight_layout(rect=(0, 0.16 if mobile else 0.13, 1, 0.84 if mobile else 0.87))
    source_shift = textwrap.fill(LABELS[lang]["source_shift"], width=56) if mobile else LABELS[lang]["source_shift"]
    fig.text(0.01, 0.01, source_shift, color="#64748b", fontsize=7)
    suffix = "-mobile" if mobile else ""
    save(fig, OUTPUT / f"rag-reranker-rank-shift{suffix}.{lang}.svg")


def generation_latency(lang: str, mobile: bool) -> None:
    rows = read_csv(GENERATION_LATENCY)
    warm = [row for row in rows if row["mode"] == "warm"]
    cold = next(row for row in rows if row["mode"] == "cold")
    stages = [
        ("retrieval_ms", "stage_retrieval", "#2563eb"),
        ("prompt_eval_ms", "stage_prompt", "#7c3aed"),
        ("eval_ms", "stage_output", "#d97706"),
        ("end_to_end_ms", "stage_end_to_end", "#0f766e"),
    ]
    width, height = (4.8, 5.2) if mobile else (8.0, 4.2)
    fig, ax = plt.subplots(figsize=(width, height))
    positions = list(range(len(stages), 0, -1))

    for position, (field, _label_key, color) in zip(positions, stages):
        values = [float(row[field]) for row in warm]
        offsets = [((index % 7) - 3) * 0.035 for index in range(len(values))]
        ax.scatter(
            values,
            [position + offset for offset in offsets],
            s=16 if mobile else 13,
            color=color,
            alpha=0.55,
            linewidths=0,
        )
        median = sorted(values)[len(values) // 2]
        ax.plot([median, median], [position - 0.24, position + 0.24], color="#0f172a", linewidth=2)

    cold_end = float(cold["end_to_end_ms"])
    end_position = positions[-1]
    ax.scatter([cold_end], [end_position], marker="D", s=36 if mobile else 30, color="#dc2626", zorder=4)
    cold_label = localized_seconds(LABELS[lang]["cold_probe"], cold_end, lang)
    ax.annotate(
        cold_label,
        (cold_end, end_position),
        xytext=(620 if not mobile else 150, end_position + (0.62 if not mobile else 0.48)),
        textcoords="data",
        arrowprops={"arrowstyle": "->", "color": "#dc2626", "lw": 1.1},
        fontsize=9 if mobile else 8.5,
        color="#991b1b",
    )

    ax.set_xscale("log")
    ax.set_xlim(7, 2300)
    ax.set_xticks([10, 100, 500, 2000] if mobile else [10, 50, 100, 500, 1000, 2000])
    ax.get_xaxis().set_major_formatter(plt.ScalarFormatter())
    ax.set_yticks(positions)
    ax.set_yticklabels([LABELS[lang][label_key] for _, label_key, _ in stages])
    label_size = 11.5 if mobile else 9
    ax.tick_params(labelsize=label_size)
    ax.set_xlabel(LABELS[lang]["generation_x"], fontsize=label_size)
    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)

    generation_title = mobile_title(LABELS[lang]["generation_title"], 29) if mobile else LABELS[lang]["generation_title"]
    ax.set_title(generation_title, loc="left", fontsize=12, fontweight="bold", pad=20)
    subtitle = mobile_title(LABELS[lang]["generation_subtitle"], 56) if mobile else LABELS[lang]["generation_subtitle"]
    fig.text(0.01, 0.955, subtitle, color="#64748b", fontsize=8.2)
    fig.tight_layout(rect=(0, 0.06, 1, 0.88))
    source_generation = textwrap.fill(LABELS[lang]["source_generation"], width=56) if mobile else LABELS[lang]["source_generation"]
    fig.text(0.01, 0.01, source_generation, color="#64748b", fontsize=7)
    suffix = "-mobile" if mobile else ""
    save(fig, OUTPUT / f"rag-generation-latency{suffix}.{lang}.svg")


def main() -> None:
    for lang in ("en", "es"):
        for mobile in (False, True):
            heatmap(lang, mobile)
            scaling(lang, mobile)
            reranker_tradeoff(lang, mobile)
            reranker_shift(lang, mobile)
            generation_latency(lang, mobile)
    print(f"wrote SVG visuals to {OUTPUT}")


if __name__ == "__main__":
    main()
