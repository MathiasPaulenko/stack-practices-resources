"""Generate bilingual SVG evidence visuals from measured CSV artifacts."""

from __future__ import annotations

import csv
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RETRIEVAL = ROOT / "artifacts" / "retrieval" / "retrieval-summary.csv"
SCALING = ROOT / "artifacts" / "scaling" / "scaling-summary.csv"
RERANKER = ROOT / "artifacts" / "reranker" / "reranker-summary.csv"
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


def save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="svg", metadata={"Date": None})
    plt.close(fig)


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


def main() -> None:
    for lang in ("en", "es"):
        for mobile in (False, True):
            heatmap(lang, mobile)
            scaling(lang, mobile)
            reranker_tradeoff(lang, mobile)
    print(f"wrote SVG visuals to {OUTPUT}")


if __name__ == "__main__":
    main()
