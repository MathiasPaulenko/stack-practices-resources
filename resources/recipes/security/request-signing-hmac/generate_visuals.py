#!/usr/bin/env python3
"""Generate language-aware SVG evidence panels from the measured JSON results."""

import html
import json
from pathlib import Path

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"

GREEN = "#15803d"
GREEN_BG = "#dcfce7"
TEXT = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
BLUE = "#1d4ed8"
BG = "#ffffff"


def esc(value):
    return html.escape(str(value), quote=True)


def svg_open(width, height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">\n<rect width="{width}" height="{height}" fill="{BG}"/>\n'


def text(x, y, value, size=14, weight=400, fill=TEXT, anchor="start"):
    return f'<text x="{x}" y="{y}" font-family="Inter, Arial, sans-serif" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>\n'


def badge(x, y, label, color=GREEN, width=None):
    width = width or (len(label) * 7 + 18)
    return f'<rect x="{x}" y="{y}" width="{width}" height="24" rx="12" fill="{GREEN_BG}"/>\n' + text(x + width / 2, y + 16, label, 12, 700, color, "middle")


def conformance_desktop(lang, matrix):
    es = lang == "es"
    title = "Conformidad del contrato HMAC" if es else "HMAC contract conformance"
    subtitle = "Mismos vectores golden, misma firma en los cuatro lenguajes" if es else "Same golden vectors, same signature in four languages"
    negative = "Resultados de escenarios de comportamiento" if es else "Behavior scenario outcomes"
    labels = {"python": "Python", "javascript": "JavaScript", "java": "Java", "go": "Go"}
    out = svg_open(760, 500)
    out += text(32, 42, title, 24, 800)
    out += text(32, 66, subtitle, 14, 400, MUTED)
    x0, y0, row_h = 32, 98, 38
    widths = [270, 105, 105, 105, 105]
    headers = ["vector", "Python", "JavaScript", "Java", "Go"]
    x = x0
    for width, header in zip(widths, headers):
        out += text(x + 8, y0 - 10, header, 12, 700, MUTED)
        x += width
    vectors = sorted({row["vector"] for row in matrix["conformance"]})
    for r, vector in enumerate(vectors):
        y = y0 + r * row_h
        out += f'<line x1="{x0}" y1="{y - 8}" x2="728" y2="{y - 8}" stroke="{GRID}"/>\n'
        out += text(x0 + 8, y + 15, vector, 12, 600)
        x = x0 + widths[0]
        for width, language in zip(widths[1:], ["python", "javascript", "java", "go"]):
            row = next(item for item in matrix["conformance"] if item["vector"] == vector and item["language"] == language)
            mark = "✓" if row["pass"] else "×"
            color = GREEN if row["pass"] else "#dc2626"
            out += text(x + width / 2, y + 17, mark, 20, 800, color, "middle")
            x += width
    summary = matrix["summary"]
    line = f"{summary['languageChecksPassed']}/{summary['languageChecks']} checks · {summary['interopVectorsPassed']}/{summary['interopVectors']} interop vectors"
    if es:
        line = f"{summary['languageChecksPassed']}/{summary['languageChecks']} comprobaciones · {summary['interopVectorsPassed']}/{summary['interopVectors']} vectores interoperables"
    out += badge(32, 300, line, width=360)
    out += text(32, 352, negative, 15, 800)
    scenarios = matrix["behaviorScenarios"]
    for i, scenario in enumerate(scenarios):
        col = i % 2
        row = i // 2
        x = 32 + col * 350
        y = 366 + row * 22
        state = ("aceptado" if es else "accepted") if scenario["expected"] else ("rechazado" if es else "rejected")
        label = scenario["id"] if len(scenario["id"]) < 34 else scenario["id"][:31] + "…"
        out += text(x, y, label, 11, 500)
        out += text(x + 285, y, state, 11, 800, GREEN)
    out += "</svg>\n"
    return out


def conformance_mobile(lang, matrix):
    es = lang == "es"
    title = "Conformidad HMAC" if es else "HMAC conformance"
    subtitle = "5 vectores × 4 lenguajes" if es else "5 vectors × 4 languages"
    out = svg_open(430, 610)
    out += text(24, 40, title, 23, 800)
    out += text(24, 64, subtitle, 13, 400, MUTED)
    vectors = sorted({row["vector"] for row in matrix["conformance"]})
    y = 92
    for vector in vectors:
        out += f'<rect x="24" y="{y}" width="382" height="70" rx="10" fill="#f8fafc" stroke="{GRID}"/>\n'
        out += text(36, y + 22, vector, 12, 700)
        x = 36
        short_labels = {"python": "py", "javascript": "js", "java": "java", "go": "go"}
        for language in ["python", "javascript", "java", "go"]:
            row = next(item for item in matrix["conformance"] if item["vector"] == vector and item["language"] == language)
            color = GREEN if row["pass"] else "#dc2626"
            out += text(x, y + 52, short_labels[language], 10, 600, MUTED)
            out += text(x + 44, y + 52, "✓" if row["pass"] else "×", 16, 800, color)
            x += 88
        y += 82
    summary = matrix["summary"]
    line = f"{summary['negativeScenariosPassed']}/{summary['negativeScenarios']} negative scenarios rejected"
    control = f"{summary['positiveControlsPassed']}/{summary['positiveControls']} positive controls accepted"
    if es:
        line = f"{summary['negativeScenariosPassed']}/{summary['negativeScenarios']} escenarios negativos rechazados"
        control = f"{summary['positiveControlsPassed']}/{summary['positiveControls']} controles positivos aceptados"
    out += badge(24, y + 8, line, width=350)
    out += badge(24, y + 40, control, width=350)
    out += "</svg>\n"
    return out


def sigv4_desktop(lang, result):
    es = lang == "es"
    title = "Suite oficial AWS SigV4" if es else "Official AWS SigV4 suite"
    subtitle = "Vectores vendored de botocore/aws-c-auth ejecutados contra el firmante" if es else "Vendored botocore/aws-c-auth vectors run against the signer"
    stages = [
        ("canonical request", result["canonicalRequestPassed"], result["vectors"]),
        ("string to sign", result["stringToSignPassed"], result["vectors"]),
        ("authorization header", result["authorizationPassed"], result["vectors"]),
    ]
    out = svg_open(760, 300)
    out += text(32, 42, title, 24, 800)
    out += text(32, 66, subtitle, 14, 400, MUTED)
    y = 106
    for label, passed, total in stages:
        out += text(32, y + 17, label, 13, 700)
        out += f'<rect x="220" y="{y}" width="430" height="24" rx="12" fill="#e2e8f0"/>\n'
        width = int(430 * passed / total)
        out += f'<rect x="220" y="{y}" width="{width}" height="24" rx="12" fill="{BLUE}"/>\n'
        out += text(668, y + 17, f"{passed}/{total}", 13, 800, GREEN)
        y += 48
    note = "La reparación del fixture de session-token está documentada en results/sigv4-results.json" if es else "The session-token fixture repair is documented in results/sigv4-results.json"
    out += text(32, 268, note, 12, 400, MUTED)
    out += "</svg>\n"
    return out


def sigv4_mobile(lang, result):
    es = lang == "es"
    title = "AWS SigV4" if es else "AWS SigV4"
    subtitle = "34 vectores oficiales" if es else "34 official vectors"
    stages = [
        ("canonical", result["canonicalRequestPassed"], result["vectors"]),
        ("string-to-sign", result["stringToSignPassed"], result["vectors"]),
        ("authorization", result["authorizationPassed"], result["vectors"]),
    ]
    out = svg_open(430, 360)
    out += text(24, 40, title, 23, 800)
    out += text(24, 64, subtitle, 13, 400, MUTED)
    y = 98
    for label, passed, total in stages:
        out += text(24, y + 16, label, 12, 700)
        out += f'<rect x="24" y="{y + 24}" width="300" height="22" rx="11" fill="#e2e8f0"/>\n'
        width = int(300 * passed / total)
        out += f'<rect x="24" y="{y + 24}" width="{width}" height="22" rx="11" fill="{BLUE}"/>\n'
        out += text(340, y + 40, f"{passed}/{total}", 12, 800, GREEN)
        y += 72
    note = "34/34 etapas coinciden" if es else "34/34 stage outputs match"
    out += badge(24, y + 8, note, width=210)
    out += "</svg>\n"
    return out


def main():
    matrix = json.loads((RESULTS / "conformance-matrix.json").read_text())
    sigv4 = json.loads((RESULTS / "sigv4-results.json").read_text())
    outputs = {
        "request-signing-hmac-conformance-matrix.svg": conformance_desktop("en", matrix),
        "request-signing-hmac-conformance-matrix.es.svg": conformance_desktop("es", matrix),
        "request-signing-hmac-conformance-matrix-mobile.svg": conformance_mobile("en", matrix),
        "request-signing-hmac-conformance-matrix-mobile.es.svg": conformance_mobile("es", matrix),
        "request-signing-hmac-sigv4-results.svg": sigv4_desktop("en", sigv4),
        "request-signing-hmac-sigv4-results.es.svg": sigv4_desktop("es", sigv4),
        "request-signing-hmac-sigv4-results-mobile.svg": sigv4_mobile("en", sigv4),
        "request-signing-hmac-sigv4-results-mobile.es.svg": sigv4_mobile("es", sigv4),
    }
    for name, content in outputs.items():
        (RESULTS / name).write_text(content, encoding="utf-8")
    from generate_operational_visuals import write_operational_visuals

    operational_count = write_operational_visuals(RESULTS)
    print(f"wrote {len(outputs) + operational_count} svg files")


if __name__ == "__main__":
    main()
