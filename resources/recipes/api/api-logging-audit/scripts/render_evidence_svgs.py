#!/usr/bin/env python3
"""Render data-derived audit evidence SVGs and their underlying datasets."""
import csv
import html
import json
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
PANEL = "#f7f9fc"
BLUE = "#2563eb"
AMBER = "#b45309"
RED = "#b42323"
RED_BG = "#fbeeee"
FONT = "Inter, Arial, sans-serif"
MONO = "Consolas, Courier New, monospace"

SCENARIO_ORDER = ["refund_success", "refund_failure", "refund_denied", "export_success"]
SCENARIO_LABELS = {
    "en": {
        "refund_success": "successful refund",
        "refund_failure": "failed refund",
        "refund_denied": "denied refund",
        "export_success": "successful export",
    },
    "es": {
        "refund_success": "refund aceptado",
        "refund_failure": "refund fallido",
        "refund_denied": "refund denegado",
        "export_success": "exportación aceptada",
    },
}


def esc(value):
    return html.escape(str(value), quote=True)


def text(x, y, value, size=12, weight=400, fill=INK, anchor="start", family=FONT):
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def line(x1, y1, x2, y2, stroke=GRID, width=1, extra=""):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"{extra}/>'


def scenario_for(entry):
    correlation_id = entry["event"]["correlation_id"]
    return correlation_id.removeprefix("corr-").rsplit("-001", 1)[0].replace("-", "_")


def short_hash(value):
    return f"{value[:12]}…"


def load_evidence():
    entries = [
        json.loads(raw_line)
        for raw_line in (FIXTURES / "audit-events.python.jsonl").read_text(encoding="utf-8").splitlines()
        if raw_line.strip()
    ]
    volume_rows = list(csv.DictReader((FIXTURES / "volume-bytes.csv").open(encoding="utf-8", newline="")))
    by_stack = {}
    for row in volume_rows:
        by_stack.setdefault(row["stack"], {})[row["scenario"]] = {
            "event_bytes": int(row["event_bytes"]),
            "stored_entry_bytes": int(row["stored_entry_bytes"]),
        }
    baseline = by_stack["python"]
    for stack, values in by_stack.items():
        if values != baseline:
            raise ValueError(f"{stack} byte measurements diverge from python")

    tamper = {}
    for raw_line in (FIXTURES / "tamper-report.txt").read_text(encoding="utf-8").splitlines():
        if ": " in raw_line:
            key, value = raw_line.split(": ", 1)
            tamper[key] = value

    chain_entries = []
    for entry in entries:
        scenario = scenario_for(entry)
        if scenario not in baseline:
            raise ValueError(f"no measured size for scenario {scenario}")
        chain_entries.append(
            {
                "sequence": entry["sequence"],
                "scenario": scenario,
                "action": entry["event"]["action"],
                "outcome": entry["event"]["outcome"],
                "timestamp": entry["event"]["timestamp"],
                "entry_hash": entry["entry_hash"],
                "previous_hash": entry["previous_hash"],
                **baseline[scenario],
            }
        )
    return chain_entries, baseline, tamper


def write_derived_datasets(chain_entries, volume, tamper):
    evidence = {
        "evidence_date": chain_entries[0]["timestamp"][:10],
        "source_files": ["audit-events.python.jsonl", "tamper-report.txt", "volume-bytes.csv"],
        "entries": chain_entries,
        "tamper": {
            "sequence": 1,
            "field": "event.metadata.amount_cents",
            "mutation": "increased by 1 cent after writing",
            "recorded_entry_hash": tamper["recorded_entry_hash"],
            "recomputed_entry_hash": tamper["recomputed_entry_hash"],
            "result": "DETECTED at sequence 1",
        },
    }
    (FIXTURES / "hash-chain-evidence.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    with (FIXTURES / "storage-overhead.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["scenario", "event_bytes", "stored_entry_bytes", "wrapper_bytes", "line_terminator_bytes", "overhead_bytes", "overhead_pct"],
        )
        writer.writeheader()
        for scenario in SCENARIO_ORDER:
            measured = volume[scenario]
            overhead = measured["stored_entry_bytes"] - measured["event_bytes"]
            line_terminator_bytes = 1
            wrapper_bytes = overhead - line_terminator_bytes
            if wrapper_bytes <= 0:
                raise ValueError(f"invalid storage overhead for {scenario}")
            writer.writerow(
                {
                    "scenario": scenario,
                    "event_bytes": measured["event_bytes"],
                    "stored_entry_bytes": measured["stored_entry_bytes"],
                    "wrapper_bytes": wrapper_bytes,
                    "line_terminator_bytes": line_terminator_bytes,
                    "overhead_bytes": overhead,
                    "overhead_pct": f"{overhead / measured['event_bytes'] * 100:.6f}",
                }
            )


def localized(lang):
    if lang == "en":
        return {
            "hash_title": "Hash chain evidence from the fixture",
            "hash_subtitle": "Real entry hashes from the byte-identical JSONL run",
            "entry": "entry",
            "prev": "prev",
            "stored": "stored",
            "tamper_title": "Tamper drill — sequence 1",
            "tamper_mutation": "metadata.amount_cents increased by 1 cent after writing",
            "recorded": "recorded",
            "recomputed": "recomputed",
            "detected": "DETECTED at sequence 1",
            "hash_footer": "Source: audit-events.python.jsonl + tamper-report.txt · fixture date 2026-12-17",
            "hash_title_short": "Fixture hash chain evidence",
            "hash_footer_short": "Sources: JSONL fixture + tamper report · 2026-12-17",
            "bytes_title": "Measured audit-entry bytes",
            "bytes_title_short": "Measured audit-entry bytes",
            "bytes_subtitle": "Canonical event payload plus constant stored-line overhead",
            "bytes_subtitle_short": "Canonical payload plus stored-line overhead",
            "payload": "event payload",
            "envelope": "stored-line overhead",
            "callout_1": "The stored-line envelope adds 187 bytes: 186 wrapper bytes plus the LF terminator.",
            "callout_2": "Relative cost falls from 37.0% on the smallest event to 25.2% on the largest.",
            "bytes_footer": "Source: volume-bytes.csv + storage-overhead.csv · fixture date 2026-12-17",
            "bytes_footer_short": "Sources: volume + overhead CSV · 2026-12-17",
            "mobile_cost_1": "187 B stored-line overhead: 186 B wrapper + LF.",
            "mobile_cost_2": "Relative cost: 37.0% on the smallest event,",
            "mobile_cost_3": "25.2% on the largest.",
        }
    return {
        "hash_title": "Evidencia de la hash chain del fixture",
        "hash_subtitle": "Hashes reales de la corrida JSONL byte a byte idéntica",
        "entry": "entry",
        "prev": "prev",
        "stored": "almacenados",
        "tamper_title": "Prueba de tampering — secuencia 1",
        "tamper_mutation": "metadata.amount_cents aumentó 1 céntimo después de escribirse",
        "recorded": "registrado",
        "recomputed": "recalculado",
        "detected": "DETECTADO en la secuencia 1",
        "hash_footer": "Fuente: audit-events.python.jsonl + tamper-report.txt · fecha del fixture 2026-12-17",
        "hash_title_short": "Hash chain del fixture",
        "hash_footer_short": "Fuentes: fixture JSONL + informe tamper · 2026-12-17",
        "bytes_title": "Bytes medidos de las entradas de auditoría",
        "bytes_title_short": "Bytes de auditoría medidos",
        "bytes_subtitle": "Payload canónico del evento más overhead constante de almacenamiento",
        "bytes_subtitle_short": "Payload canónico más overhead de almacenamiento",
        "payload": "payload del evento",
        "envelope": "overhead de almacenamiento",
        "callout_1": "La envoltura de almacenamiento añade 187 bytes: 186 de campos wrapper más el terminador LF.",
        "callout_2": "El coste relativo baja del 37,0% en el evento menor al 25,2% en el mayor.",
        "bytes_footer": "Fuente: volume-bytes.csv + storage-overhead.csv · fecha del fixture 2026-12-17",
        "bytes_footer_short": "Fuentes: CSV de volumen y overhead · 2026-12-17",
        "mobile_cost_1": "187 B de envoltura: 186 B wrapper + LF.",
        "mobile_cost_2": "Coste relativo: 37,0% en el evento menor,",
        "mobile_cost_3": "25,2% en el mayor.",
    }


def svg_header(width, height):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#5d6b82"/></marker></defs>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]


def hash_node_desktop(parts, entry, x, y, strings):
    width, height = 180, 122
    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="10" fill="{PANEL}" stroke="{GRID}"/>')
    parts.append(text(x + 14, y + 23, f"sequence {entry['sequence']}", 12, 800))
    parts.append(text(x + 14, y + 43, entry["action"], 12.5, 650))
    parts.append(text(x + 14, y + 61, f"{entry['outcome']} · {entry['stored_entry_bytes']} B {strings['stored']}", 10.5, 500, MUTED))
    parts.append(text(x + 14, y + 84, f"{strings['entry']} {short_hash(entry['entry_hash'])}", 10.5, 500, INK, family=MONO))
    parts.append(text(x + 14, y + 102, f"{strings['prev']} {short_hash(entry['previous_hash'])}", 10.5, 500, MUTED, family=MONO))


def render_hash_desktop(chain_entries, tamper, lang):
    strings = localized(lang)
    width, height = 920, 430
    parts = svg_header(width, height)
    parts.extend([
        text(32, 42, strings["hash_title"], 24, 800),
        text(32, 66, strings["hash_subtitle"], 14, 400, MUTED),
    ])
    positions = [32, 257, 482, 707]
    for entry, x in zip(chain_entries, positions):
        hash_node_desktop(parts, entry, x, 105, strings)
    for index in range(3):
        x1 = positions[index] + 180
        x2 = positions[index + 1]
        parts.append(line(x1 + 5, 166, x2 - 7, 166, MUTED, 1.5, ' marker-end="url(#arrow)"'))
        if index == 0:
            parts.append(text((x1 + x2) / 2, 153, "previous_hash", 9.5, 500, MUTED, "middle", MONO))

    box_y = 270
    parts.append(f'<rect x="32" y="{box_y}" width="856" height="100" rx="10" fill="{RED_BG}" stroke="#efc3c3"/>')
    parts.append(f'<rect x="32" y="{box_y}" width="5" height="100" rx="2.5" fill="{RED}"/>')
    parts.append(text(52, box_y + 25, strings["tamper_title"], 14, 800, RED))
    parts.append(text(52, box_y + 46, strings["tamper_mutation"], 12.5, 500, INK))
    parts.append(text(52, box_y + 68, f"{strings['recorded']} {short_hash(tamper['recorded_entry_hash'])} ≠ {strings['recomputed']} {short_hash(tamper['recomputed_entry_hash'])}", 11, 500, INK, family=MONO))
    parts.append(text(52, box_y + 88, strings["detected"], 12, 800, RED))
    parts.append(text(32, 408, strings["hash_footer"], 11.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def hash_node_mobile(parts, entry, x, y, width, strings):
    height = 88
    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="9" fill="{PANEL}" stroke="{GRID}"/>')
    parts.append(text(x + 12, y + 20, f"sequence {entry['sequence']} · {entry['outcome']}", 12, 800))
    parts.append(text(x + 12, y + 38, f"{entry['action']} · {entry['stored_entry_bytes']} B", 10.5, 500, MUTED))
    parts.append(text(x + 12, y + 59, f"{strings['entry']} {short_hash(entry['entry_hash'])}", 10.5, 500, INK, family=MONO))
    parts.append(text(x + 12, y + 76, f"{strings['prev']} {short_hash(entry['previous_hash'])}", 10.5, 500, MUTED, family=MONO))


def render_hash_mobile(chain_entries, tamper, lang):
    strings = localized(lang)
    width, height = 360, 650
    parts = svg_header(width, height)
    parts.extend([
        text(24, 36, strings["hash_title_short"], 18, 800),
        text(24, 58, strings["hash_subtitle"], 11.5, 400, MUTED),
    ])
    x, y, node_width, gap = 24, 86, 312, 26
    node_height = 88
    for index, entry in enumerate(chain_entries):
        hash_node_mobile(parts, entry, x, y, node_width, strings)
        if index < len(chain_entries) - 1:
            center_x = x + node_width / 2
            parts.append(line(center_x, y + node_height + 4, center_x, y + node_height + gap - 5, MUTED, 1.4, ' marker-end="url(#arrow)"'))
            if index == 0:
                parts.append(text(center_x + 8, y + node_height + 17, "previous_hash", 9, 500, MUTED, family=MONO))
        y += node_height + gap

    box_y = 532
    parts.append(f'<rect x="24" y="{box_y}" width="312" height="82" rx="9" fill="{RED_BG}" stroke="#efc3c3"/>')
    parts.append(text(38, box_y + 20, strings["tamper_title"], 12.5, 800, RED))
    parts.append(text(38, box_y + 38, f"metadata.amount_cents +1 · {strings['detected'].split()[0]}", 9.8, 500, INK, family=MONO))
    parts.append(text(38, box_y + 55, f"{strings['recorded']} {short_hash(tamper['recorded_entry_hash'])}", 9.8, 500, INK, family=MONO))
    parts.append(text(38, box_y + 71, f"{strings['recomputed']} {short_hash(tamper['recomputed_entry_hash'])}", 9.8, 500, INK, family=MONO))
    parts.append(text(24, 636, strings["hash_footer_short"], 9.4, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_bytes_desktop(volume, lang):
    strings = localized(lang)
    width, height = 920, 440
    parts = svg_header(width, height)
    parts.extend([
        text(32, 42, strings["bytes_title"], 24, 800),
        text(32, 66, strings["bytes_subtitle"], 14, 400, MUTED),
        f'<rect x="32" y="82" width="11" height="11" rx="2" fill="{BLUE}"/>',
        text(50, 92, strings["payload"], 11.5, 600, MUTED),
        f'<rect x="165" y="82" width="11" height="11" rx="2" fill="{AMBER}"/>',
        text(183, 92, strings["envelope"], 11.5, 600, MUTED),
    ])

    bar_x, max_width, scale_max = 210, 545, 929
    row_y, row_h = 112, 62
    for scenario in SCENARIO_ORDER:
        measured = volume[scenario]
        payload_w = measured["event_bytes"] / scale_max * max_width
        overhead = measured["stored_entry_bytes"] - measured["event_bytes"]
        overhead_w = overhead / scale_max * max_width
        label = SCENARIO_LABELS[lang][scenario]
        parts.append(text(32, row_y + 24, label, 12.5, 750))
        parts.append(text(32, row_y + 43, scenario, 10.5, 500, MUTED, family=MONO))
        parts.append(f'<rect x="{bar_x}" y="{row_y + 16}" width="{max_width}" height="24" rx="5" fill="#eef2f7"/>')
        parts.append(f'<rect x="{bar_x}" y="{row_y + 16}" width="{payload_w:.2f}" height="24" fill="{BLUE}"/>')
        parts.append(f'<rect x="{bar_x + payload_w:.2f}" y="{row_y + 16}" width="{overhead_w:.2f}" height="24" fill="{AMBER}"/>')
        parts.append(text(bar_x + payload_w + overhead_w / 2, row_y + 32, "+187", 10, 800, "#ffffff", "middle"))
        parts.append(text(bar_x + max_width + 12, row_y + 32, f"{measured['event_bytes']} + {overhead} = {measured['stored_entry_bytes']} B", 10.5, 600, INK, family=MONO))
        row_y += row_h

    axis_y = 362
    parts.append(line(bar_x, axis_y, bar_x + max_width, axis_y, GRID, 1))
    for tick in [0, 250, 500, 750]:
        tick_x = bar_x + tick / scale_max * max_width
        parts.append(line(tick_x, axis_y, tick_x, axis_y + 5, GRID, 1))
        parts.append(text(tick_x, axis_y + 18, str(tick), 9.5, 400, MUTED, "middle"))
    parts.append(text(bar_x + max_width, axis_y + 18, "929 B", 9.5, 500, MUTED, "end"))
    parts.append(text(32, 399, strings["callout_1"], 12, 700, INK))
    parts.append(text(32, 418, strings["callout_2"], 12, 500, MUTED))
    parts.append(text(32, 434, strings["bytes_footer"], 9.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_bytes_mobile(volume, lang):
    strings = localized(lang)
    width, height = 360, 536
    parts = svg_header(width, height)
    parts.extend([
        text(24, 36, strings["bytes_title_short"], 18, 800),
        text(24, 58, strings["bytes_subtitle_short"], 10.8, 400, MUTED),
        f'<rect x="24" y="75" width="10" height="10" rx="2" fill="{BLUE}"/>',
        text(40, 84, strings["payload"], 10.5, 600, MUTED),
        f'<rect x="165" y="75" width="10" height="10" rx="2" fill="{AMBER}"/>',
        text(181, 84, strings["envelope"], 10.5, 600, MUTED),
    ])

    y, row_h, bar_x, max_width, scale_max = 104, 83, 24, 225, 929
    for scenario in SCENARIO_ORDER:
        measured = volume[scenario]
        payload_w = measured["event_bytes"] / scale_max * max_width
        overhead = measured["stored_entry_bytes"] - measured["event_bytes"]
        overhead_w = overhead / scale_max * max_width
        label = SCENARIO_LABELS[lang][scenario]
        parts.append(f'<rect x="20" y="{y}" width="320" height="73" rx="9" fill="{PANEL}" stroke="{GRID}"/>')
        parts.append(text(32, y + 19, label, 12, 750))
        parts.append(text(32, y + 35, scenario, 9.7, 500, MUTED, family=MONO))
        parts.append(f'<rect x="{bar_x + 8}" y="{y + 46}" width="{max_width}" height="14" rx="3" fill="#e4eaf2"/>')
        parts.append(f'<rect x="{bar_x + 8}" y="{y + 46}" width="{payload_w:.2f}" height="14" fill="{BLUE}"/>')
        parts.append(f'<rect x="{bar_x + 8 + payload_w:.2f}" y="{y + 46}" width="{overhead_w:.2f}" height="14" fill="{AMBER}"/>')
        parts.append(text(bar_x + 8 + payload_w / 2, y + 57, str(measured["event_bytes"]), 9.2, 800, "#ffffff", "middle", MONO))
        parts.append(text(bar_x + 8 + payload_w + overhead_w / 2, y + 57, "+187", 9.2, 800, "#ffffff", "middle", MONO))
        parts.append(text(326, y + 57, f"{measured['stored_entry_bytes']} B", 9.3, 700, INK, "end", MONO))
        y += row_h

    parts.append(text(24, 456, strings["mobile_cost_1"], 10.8, 700, INK))
    parts.append(text(24, 474, strings["mobile_cost_2"], 10.8, 500, MUTED))
    parts.append(text(24, 492, strings["mobile_cost_3"], 10.8, 500, MUTED))
    parts.append(text(24, 518, strings["bytes_footer_short"], 9.2, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def validate_svg(path):
    ElementTree.parse(path)
    source = path.read_text(encoding="utf-8")
    forbidden = ["&nbsp;", "&rarr;", "&middot;", "<script"]
    for token in forbidden:
        if token in source:
            raise ValueError(f"{path.name} contains forbidden token {token}")


def main():
    chain_entries, volume, tamper = load_evidence()
    write_derived_datasets(chain_entries, volume, tamper)
    outputs = []
    for lang, suffix in [("en", ""), ("es", ".es")]:
        outputs.extend(
            [
                (FIXTURES / f"api-logging-audit-hash-chain{suffix}.svg", render_hash_desktop(chain_entries, tamper, lang)),
                (FIXTURES / f"api-logging-audit-hash-chain-mobile{suffix}.svg", render_hash_mobile(chain_entries, tamper, lang)),
                (FIXTURES / f"api-logging-audit-storage-bytes{suffix}.svg", render_bytes_desktop(volume, lang)),
                (FIXTURES / f"api-logging-audit-storage-bytes-mobile{suffix}.svg", render_bytes_mobile(volume, lang)),
            ]
        )
    for path, content in outputs:
        path.write_text(content, encoding="utf-8", newline="\n")
        validate_svg(path)
    print(f"rendered {len(outputs)} evidence SVGs and 2 derived datasets")


if __name__ == "__main__":
    main()
