"""Generate operational evidence panels from the proxy and replay/rotation JSON results."""

import json

from generate_visuals import BG, GREEN, GRID, MUTED, TEXT, badge, svg_open, text


def short_hash(value):
    return f"{value[:8]}…{value[-8:]}"


def proxy_desktop(lang, result):
    es = lang == "es"
    title = "Mutación real interceptada con mitmproxy" if es else "Real mutation intercepted with mitmproxy"
    subtitle = "El cliente firma bytes originales; el proxy muta después de firmar" if es else "The client signs the original bytes; the proxy mutates after signing"
    headers = ["caso", "bytes observados", "resultado"] if es else ["case", "observed bytes", "outcome"]
    labels = {
        "valid-control": "control válido" if es else "valid control",
        "whitespace-mutation": "espacio insertado" if es else "inserted whitespace",
        "plus-mutation": "%20 → +",
    }
    out = svg_open(760, 390)
    out += text(32, 42, title, 24, 800)
    out += text(32, 66, subtitle, 14, 400, MUTED)
    widths = [165, 355, 160]
    x_positions = [32, 205, 566]
    for x, header in zip(x_positions, headers):
        out += text(x, 102, header, 12, 700, MUTED)
    y = 128
    for row in result["flows"]:
        out += f'<line x1="32" y1="{y - 16}" x2="728" y2="{y - 16}" stroke="{GRID}"/>\n'
        out += text(32, y + 5, labels.get(row["case"], row["case"]), 12, 700)
        client = short_hash(row["clientBodySha256"])
        upstream = short_hash(row["upstreamBodySha256"])
        byte_line = f"cliente {client} → upstream {upstream}" if es else f"client {client} → upstream {upstream}"
        out += text(205, y - 3, byte_line, 11, 500)
        query_note = row["upstreamCanonicalQuery"]
        if row["case"] == "valid-control":
            query_note = "body/query sin cambios" if es else "body/query unchanged"
        elif row["case"] == "plus-mutation":
            query_note = "query upstream: " + query_note if es else "upstream query: " + query_note
        else:
            query_note = "hash del body cambió" if es else "body hash changed"
        out += text(205, y + 18, query_note, 10, 400, MUTED)
        accepted = row["status"] == 200
        state = (f"{row['status']} aceptado" if es else f"{row['status']} accepted") if accepted else (f"{row['status']} rechazado" if es else f"{row['status']} rejected")
        out += text(705, y + 8, state, 12, 800, GREEN if accepted else "#dc2626", "end")
        y += 66
    summary = result["summary"]
    badge_label = f"{summary['accepted']} aceptado · {summary['rejected']} rechazados" if es else f"{summary['accepted']} accepted · {summary['rejected']} rejected"
    out += badge(32, 330, badge_label, width=250)
    out += text(32, 372, "Fuente reproducible: run_proxy_lab.py + results/proxy-lab.json" if es else "Runnable source: run_proxy_lab.py + results/proxy-lab.json", 11, 400, MUTED)
    out += "</svg>\n"
    return out


def proxy_mobile(lang, result):
    es = lang == "es"
    title = "Mutación con mitmproxy" if es else "mitmproxy mutation"
    out = svg_open(430, 500)
    out += text(24, 40, title, 23, 800)
    subtitle = "firma antes del proxy; mutación después" if es else "sign before proxy; mutate after"
    out += text(24, 64, subtitle, 12, 400, MUTED)
    labels = {
        "valid-control": "control válido" if es else "valid control",
        "whitespace-mutation": "espacio insertado" if es else "inserted whitespace",
        "plus-mutation": "%20 → +",
    }
    y = 88
    for row in result["flows"]:
        accepted = row["status"] == 200
        color = GREEN if accepted else "#dc2626"
        out += f'<rect x="24" y="{y}" width="382" height="106" rx="10" fill="#f8fafc" stroke="{GRID}"/>\n'
        out += text(36, y + 24, labels.get(row["case"], row["case"]), 12, 800)
        out += text(394, y + 24, str(row["status"]), 14, 800, color, "end")
        out += text(36, y + 50, ("cliente " if es else "client ") + short_hash(row["clientBodySha256"]), 10, 500, MUTED)
        out += text(36, y + 70, "upstream " + short_hash(row["upstreamBodySha256"]), 10, 500, MUTED)
        base = "aceptado" if accepted else "rechazado"
        if not es:
            base = "accepted" if accepted else "rejected"
        detail = base if row["case"] != "plus-mutation" else base + " · query %2B"
        out += text(36, y + 94, detail, 11, 800, color)
        y += 122
    out += text(24, y + 8, "Fuente: results/proxy-lab.json" if es else "Source: results/proxy-lab.json", 10, 400, MUTED)
    out += "</svg>\n"
    return out


def mark(value):
    return "✓" if value else "×"


def ops_desktop(lang, result):
    es = lang == "es"
    title = "Orden de replay y rotación verificados" if es else "Verified replay ordering and rotation"
    subtitle = "Escenarios deterministas ejecutados contra los artefactos del companion" if es else "Deterministic scenarios run against the companion artifacts"
    out = svg_open(760, 500)
    out += text(32, 42, title, 24, 800)
    out += text(32, 66, subtitle, 14, 400, MUTED)
    out += text(32, 106, "Control anti-replay" if es else "Replay gate", 15, 800)
    out += text(405, 106, "Rotación de claves" if es else "Key rotation", 15, 800)
    replay_headers = ["paso", "firma", "estado", "acepta"] if es else ["step", "sig", "state", "accept"]
    x_replay = [32, 205, 265, 330]
    for x, header in zip(x_replay, replay_headers):
        out += text(x, 132, header, 11, 700, MUTED)
    replay_labels = {
        "valid-first": "primera válida" if es else "first valid",
        "exact-replay": "replay exacto" if es else "exact replay",
        "bad-signature-fresh-key": "firma mala, clave nueva" if es else "bad sig, fresh key",
        "valid-after-bad-signature": "válida posterior" if es else "later valid",
    }
    y = 158
    for row in result["replay"]:
        out += f'<line x1="32" y1="{y - 13}" x2="388" y2="{y - 13}" stroke="{GRID}"/>\n'
        out += text(32, y + 3, replay_labels[row["id"]], 11, 700)
        for x, value in zip(x_replay[1:], [row["signatureVerified"], row["replayStateInserted"], row["accepted"]]):
            out += text(x + 13, y + 5, mark(value), 15, 800, GREEN if value else "#dc2626", "middle")
        y += 48
    note = "La firma mala no quema la clave de replay" if es else "A bad signature does not burn the replay key"
    out += text(32, 368, note, 11, 500, MUTED)
    rot_labels = {
        "overlap-before-rotation-v1": "solapamiento: antes" if es else "overlap: before",
        "overlap-during-window": "solapamiento: ventana" if es else "overlap: window",
        "overlap-after-window": "solapamiento: expira" if es else "overlap: expired",
        "versioned-during-rollout": "con versión: despliegue" if es else "versioned: rollout",
        "versioned-after-v1-retired": "con versión: v1 retirada" if es else "versioned: v1 retired",
    }
    rot_headers = ["paso", "v1", "v2"] if es else ["step", "v1", "v2"]
    x_rot = [405, 635, 690]
    for x, header in zip(x_rot, rot_headers):
        out += text(x, 132, header, 11, 700, MUTED)
    y = 158
    for row in result["rotation"]:
        out += f'<line x1="405" y1="{y - 13}" x2="728" y2="{y - 13}" stroke="{GRID}"/>\n'
        out += text(405, y + 3, rot_labels[row["id"]], 11, 700)
        out += text(x_rot[1] + 13, y + 5, mark(row["v1Accepted"]), 15, 800, GREEN if row["v1Accepted"] else "#dc2626", "middle")
        out += text(x_rot[2] + 13, y + 5, mark(row["v2Accepted"]), 15, 800, GREEN if row["v2Accepted"] else "#dc2626", "middle")
        y += 48
    summary = result["summary"]
    if summary["pass"]:
        label = "replay ✓ · rotación ✓" if es else "replay ✓ · rotation ✓"
    else:
        label = "fallo" if es else "failed"
    out += badge(405, 402, label, width=180)
    out += text(32, 454, "Fuente reproducible: run_operational_evidence.py + results/replay-rotation.json" if es else "Runnable source: run_operational_evidence.py + results/replay-rotation.json", 11, 400, MUTED)
    out += "</svg>\n"
    return out


def ops_mobile(lang, result):
    es = lang == "es"
    title = "Replay y rotación" if es else "Replay and rotation"
    out = svg_open(430, 770)
    out += text(24, 40, title, 23, 800)
    out += text(24, 64, "escenarios ejecutados" if es else "executed scenarios", 12, 400, MUTED)
    out += text(24, 94, "Replay", 14, 800)
    replay_labels = {
        "valid-first": "primera válida" if es else "first valid",
        "exact-replay": "replay exacto" if es else "exact replay",
        "bad-signature-fresh-key": "firma mala, clave nueva" if es else "bad sig, fresh key",
        "valid-after-bad-signature": "válida posterior" if es else "later valid",
    }
    y = 116
    for row in result["replay"]:
        out += f'<rect x="24" y="{y}" width="382" height="58" rx="9" fill="#f8fafc" stroke="{GRID}"/>\n'
        out += text(36, y + 22, replay_labels[row["id"]], 11, 800)
        bits = f"sig {mark(row['signatureVerified'])} · estado {mark(row['replayStateInserted'])} · acepta {mark(row['accepted'])}" if es else f"sig {mark(row['signatureVerified'])} · state {mark(row['replayStateInserted'])} · accept {mark(row['accepted'])}"
        out += text(36, y + 44, bits, 11, 700, GREEN if row["accepted"] else "#dc2626")
        y += 70
    out += text(24, y + 10, "Rotación" if es else "Rotation", 14, 800)
    y += 32
    rot_labels = {
        "overlap-before-rotation-v1": "solapamiento: antes" if es else "overlap: before",
        "overlap-during-window": "solapamiento: ventana" if es else "overlap: window",
        "overlap-after-window": "solapamiento: expira" if es else "overlap: expired",
        "versioned-during-rollout": "con versión: despliegue" if es else "versioned: rollout",
        "versioned-after-v1-retired": "con versión: v1 retirada" if es else "versioned: v1 retired",
    }
    for row in result["rotation"]:
        out += f'<rect x="24" y="{y}" width="382" height="50" rx="9" fill="#f8fafc" stroke="{GRID}"/>\n'
        out += text(36, y + 20, rot_labels[row["id"]], 11, 800)
        out += text(36, y + 39, f"v1 {mark(row['v1Accepted'])} · v2 {mark(row['v2Accepted'])}", 11, 700, TEXT)
        y += 60
    out += text(24, y + 4, "Fuente: results/replay-rotation.json" if es else "Source: results/replay-rotation.json", 10, 400, MUTED)
    out += "</svg>\n"
    return out


def write_operational_visuals(results_dir):
    proxy = json.loads((results_dir / "proxy-lab.json").read_text(encoding="utf-8"))
    ops = json.loads((results_dir / "replay-rotation.json").read_text(encoding="utf-8"))
    outputs = {
        "request-signing-hmac-proxy-mutation.svg": proxy_desktop("en", proxy),
        "request-signing-hmac-proxy-mutation.es.svg": proxy_desktop("es", proxy),
        "request-signing-hmac-proxy-mutation-mobile.svg": proxy_mobile("en", proxy),
        "request-signing-hmac-proxy-mutation-mobile.es.svg": proxy_mobile("es", proxy),
        "request-signing-hmac-replay-rotation.svg": ops_desktop("en", ops),
        "request-signing-hmac-replay-rotation.es.svg": ops_desktop("es", ops),
        "request-signing-hmac-replay-rotation-mobile.svg": ops_mobile("en", ops),
        "request-signing-hmac-replay-rotation-mobile.es.svg": ops_mobile("es", ops),
    }
    for name, content in outputs.items():
        (results_dir / name).write_text(content, encoding="utf-8")
    return len(outputs)


if __name__ == "__main__":
    from pathlib import Path

    count = write_operational_visuals(Path(__file__).parent / "results")
    print(f"wrote {count} operational svg files")
