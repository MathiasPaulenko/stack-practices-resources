"""Render the workflow_call rerun evidence as an SVG timeline."""

import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "workflow-call-contract-runs.json"

LABELS = {
    "en": {
        "title": "Re-run semantics with a moving reusable-workflow branch",
        "measured": "Measured",
        "run": "run",
        "attempt": "attempt",
        "initial": "initial run",
        "failed": "re-run failed jobs",
        "all": "re-run all jobs",
        "failure": "failure",
        "success": "success",
        "branch": "branch moved forward before this attempt",
        "same": "same resolved SHA",
        "new": "branch resolved again",
        "source": "Source: workflow-call-contract-runs.json in this repository",
    },
    "es": {
        "title": "Semántica de re-run con una rama reusable en movimiento",
        "measured": "Medido",
        "run": "run",
        "attempt": "intento",
        "initial": "run inicial",
        "failed": "re-run failed jobs",
        "all": "re-run all jobs",
        "failure": "failure",
        "success": "success",
        "branch": "la rama avanzó antes de este intento",
        "same": "mismo SHA resuelto",
        "new": "rama resuelta otra vez",
        "source": "Fuente: workflow-call-contract-runs.json en este repositorio",
    },
}

ATTEMPT_KEYS = ["initial", "failed", "all"]


def load_attempts() -> tuple[dict, list[dict]]:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    scenario = next(item for item in data["scenarios"] if item["id"] == "rerun-semantics")
    return data, scenario["attempts"]


def color_for(conclusion: str) -> tuple[str, str]:
    return ("#188038", "#e8f5ec") if conclusion == "success" else ("#c5221f", "#fdeceb")


def short_sha(sha: str) -> str:
    return sha[:7]


def render(lang: str) -> str:
    data, attempts = load_attempts()
    labels = LABELS[lang]
    scenario = next(item for item in data["scenarios"] if item["id"] == "rerun-semantics")
    sha_transition = f"{short_sha(attempts[0]['resolvedSha'])} → {short_sha(attempts[-1]['resolvedSha'])}"
    width, height = 980, 390
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["measuredAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="32" y="38" font-family="Arial, sans-serif" font-size="24" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="32" y="64" font-family="Arial, sans-serif" font-size="14" fill="#5c667a">{escape(labels["run"])} {scenario["runId"]} · {escape(labels["measured"])}: {escape(data["methodology"]["measuredAt"])}</text>',
    ]
    xs = [52, 367, 682]
    for index, attempt in enumerate(attempts):
        x = xs[index]
        color, soft = color_for(attempt["conclusion"])
        marker = "v1" if "v1" in attempt["evidence"][-1] else "v2"
        note = labels["initial"] if index == 0 else (labels["same"] if index == 1 else labels["new"])
        parts.extend([
            f'<rect x="{x}" y="112" width="246" height="176" rx="10" fill="{soft}"/>',
            f'<text x="{x + 18}" y="141" font-family="Arial, sans-serif" font-size="15" font-weight="700" fill="#172033">{escape(labels["attempt"])} {attempt["attempt"]} · {escape(labels[ATTEMPT_KEYS[index]])}</text>',
            f'<rect x="{x + 18}" y="157" width="74" height="24" rx="12" fill="{color}"/>',
            f'<text x="{x + 55}" y="174" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">{escape(labels[attempt["conclusion"]])}</text>',
            f'<text x="{x + 18}" y="210" font-family="Consolas, monospace" font-size="15" fill="#172033">SHA {escape(short_sha(attempt["resolvedSha"]))}</text>',
            f'<text x="{x + 18}" y="236" font-family="Consolas, monospace" font-size="15" fill="#172033">marker {escape(marker)}</text>',
            f'<text x="{x + 18}" y="265" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(note)}</text>',
        ])
        if index < 2:
            ax = x + 258
            parts.extend([
                f'<line x1="{ax}" y1="198" x2="{ax + 44}" y2="198" stroke="#8a94a6" stroke-width="2"/>',
                f'<path d="M {ax + 44} 198 l -8 -5 v 10 z" fill="#8a94a6"/>',
            ])
    parts.extend([
        '<rect x="52" y="310" width="876" height="38" rx="8" fill="#f2f5f9"/>',
        f'<text x="68" y="334" font-family="Arial, sans-serif" font-size="14" fill="#172033">{escape(labels["branch"])}: {escape(sha_transition)}</text>',
        f'<text x="32" y="{height - 18}" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def render_mobile(lang: str) -> str:
    data, attempts = load_attempts()
    labels = LABELS[lang]
    scenario = next(item for item in data["scenarios"] if item["id"] == "rerun-semantics")
    sha_transition = f"{short_sha(attempts[0]['resolvedSha'])} → {short_sha(attempts[-1]['resolvedSha'])}"
    width = 420
    y = 88
    cards = []
    for index, attempt in enumerate(attempts):
        color, soft = color_for(attempt["conclusion"])
        marker = "v1" if "v1" in attempt["evidence"][-1] else "v2"
        note = labels["initial"] if index == 0 else (labels["same"] if index == 1 else labels["new"])
        cards.extend([
            f'<rect x="20" y="{y}" width="380" height="114" rx="9" fill="{soft}"/>',
            f'<text x="34" y="{y + 25}" font-family="Arial, sans-serif" font-size="15" font-weight="700" fill="#172033">{escape(labels["attempt"])} {attempt["attempt"]} · {escape(labels[ATTEMPT_KEYS[index]])}</text>',
            f'<rect x="286" y="{y + 10}" width="92" height="23" rx="11.5" fill="{color}"/>',
            f'<text x="332" y="{y + 26}" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">{escape(labels[attempt["conclusion"]])}</text>',
            f'<text x="34" y="{y + 55}" font-family="Consolas, monospace" font-size="15" fill="#172033">SHA {escape(short_sha(attempt["resolvedSha"]))} · marker {escape(marker)}</text>',
            f'<text x="34" y="{y + 84}" font-family="Arial, sans-serif" font-size="14" fill="#5c667a">{escape(note)}</text>',
        ])
        if index < 2:
            cards.extend([
                f'<line x1="210" y1="{y + 114}" x2="210" y2="{y + 134}" stroke="#8a94a6" stroke-width="2"/>',
                f'<path d="M 210 {y + 134} l -5 -8 h 10 z" fill="#8a94a6"/>',
            ])
        y += 140
    height = y + 58
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["measuredAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="20" y="32" font-family="Arial, sans-serif" font-size="20" font-weight="700" fill="#172033">Re-run workflow_call</text>',
        f'<text x="20" y="57" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(labels["run"])} {scenario["runId"]} · {escape(data["methodology"]["measuredAt"])}</text>',
        *cards,
        f'<rect x="20" y="{y - 10}" width="380" height="34" rx="8" fill="#f2f5f9"/>',
        f'<text x="34" y="{y + 12}" font-family="Arial, sans-serif" font-size="13" fill="#172033">{escape(sha_transition)}</text>',
        f'<text x="20" y="{height - 10}" font-family="Arial, sans-serif" font-size="12" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ]
    return "\n".join(parts) + "\n"


def main() -> None:
    for lang, suffix in [("en", ""), ("es", ".es")]:
        (HERE / f"workflow-call-rerun-timeline{suffix}.svg").write_text(render(lang), encoding="utf-8", newline="\n")
        (HERE / f"workflow-call-rerun-timeline-mobile{suffix}.svg").write_text(render_mobile(lang), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
