"""Build the measured DLQ evidence matrix and SVG visualizations from experiment outputs."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def read(path: str) -> str:
    return (RESULTS / path).read_text(encoding="utf-8").strip()


def main() -> None:
    rabbit = json.loads(read("rabbitmq-result.json"))
    sqs = json.loads(read("sqs-result.json"))
    classic_output = read("kafka-classic-dlq-output.txt")
    share_output = read("kafka-share-dlq-output.txt")
    feature = read("kafka-share-feature.txt")

    rows = [
        {
            "system": "SQS standard",
            "shape": "broker-native redrive",
            "measured_trigger": sqs["trigger"],
            "metadata": "message attributes survive; receive count observed as 4 in the DLQ under LocalStack",
            "payload": "copied",
            "replay": "native redrive in AWS; manual in the lab",
            "ordering": "no strict ordering in standard queues",
            "evidence": "measured in LocalStack; AWS retention behavior documented separately",
        },
        {
            "system": "RabbitMQ quorum",
            "shape": "broker-native DLX by policy",
            "measured_trigger": f"{rabbit['trigger']}; fourth delivery carried x-delivery-count=3",
            "metadata": "x-death, x-first-death-queue, x-first-death-reason",
            "payload": "copied",
            "replay": "manual republish",
            "ordering": "message leaves the original queue sequence",
            "evidence": "measured in RabbitMQ 4",
        },
        {
            "system": "Kafka consumer group",
            "shape": "client-managed DLT",
            "measured_trigger": "application validation failure after retry budget",
            "metadata": "custom error.type/error.message/original.* headers",
            "payload": "copied only if the client copies it",
            "replay": "manual republish; consumer offsets decide whether replay is seen",
            "ordering": "publishing to the DLT lets the source offset advance and breaks key order",
            "evidence": "measured in Kafka 4.4.0",
        },
        {
            "system": "Kafka share group",
            "shape": "broker-side DLQ (share.version=2)",
            "measured_trigger": "explicit AcknowledgeType.REJECT; delivery-count exhaustion also applies",
            "metadata": "__dlq.errors.topic/partition/offset/group/delivery.count/message",
            "payload": "copied because errors.deadletterqueue.copy.record.enable=true",
            "replay": "manual republish",
            "ordering": "share groups are per-record work queues, not ordered partitions",
            "evidence": "measured in Kafka 4.4.0",
        },
    ]

    dataset = {
        "generated_at": "2026-12-07",
        "input": "fixtures/poison-order.json",
        "versions": {
            "rabbitmq": "rabbitmq:4-management-alpine",
            "kafka": "apache/kafka:4.4.0",
            "localstack": "localstack/localstack:4.11.1",
        },
        "kafka_share_feature": feature,
        "rows": rows,
        "raw_outputs": {
            "kafka_classic": classic_output,
            "kafka_share": share_output,
        },
    }
    (RESULTS / "evidence-matrix.json").write_text(json.dumps(dataset, indent=2), encoding="utf-8")

    markdown = ["| System | DLQ shape | Measured trigger | Metadata in DLQ | Payload | Replay |", "|---|---|---|---|---|---|"]
    for row in rows:
        markdown.append(
            f"| {row['system']} | {row['shape']} | {row['measured_trigger']} | {row['metadata']} | {row['payload']} | {row['replay']} |"
        )
    (RESULTS / "evidence-matrix.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")

    write_svg(rows, RESULTS / "dlq-capability-matrix.svg", mobile=False)
    write_svg(rows, RESULTS / "dlq-capability-matrix-mobile.svg", mobile=True)
    translate_svg(RESULTS / "dlq-capability-matrix.svg", RESULTS / "dlq-capability-matrix.es.svg")
    translate_svg(RESULTS / "dlq-capability-matrix-mobile.svg", RESULTS / "dlq-capability-matrix-mobile.es.svg")
    print("built evidence-matrix.json, evidence-matrix.md and SVG visualizations")


SPANISH_SVG_TEXT = {
    "What survived the poison-message experiment?": "¿Qué sobrevivió al experimento del mensaje tóxico?",
    "Same schema-invalid order payload · SQS/LocalStack, RabbitMQ 4, Kafka 4.4.0 · measured 2026-12-07": "Mismo payload de pedido inválido · SQS/LocalStack, RabbitMQ 4, Kafka 4.4.0 · medido el 2026-12-07",
    "Payload copied": "Payload copiado",
    "Replay path": "Ruta de replay",
    "Ordering effect": "Efecto en el orden",
    "broker-native redrive": "redrive broker-native",
    "broker-native DLX by policy": "DLX broker-native por política",
    "client-managed DLT": "DLT gestionado por cliente",
    "copied only if the client copies it": "copiado solo si el cliente lo copia",
    "copied because": "copiado porque",
    "copied": "copiado",
    "native redrive in AWS": "redrive nativo en AWS",
    "manual republish": "republicación manual",
    "no strict ordering in standard queues": "sin orden estricto en colas standard",
    "message leaves the original queue sequence": "sale de la secuencia original de la cola",
    "publishing to the DLT lets the source": "publicar en el DLT avanza el offset",
    "offset advance and breaks key order": "y rompe el orden por key",
    "publishing to the DLT lets the source offset advance and": "publicar en el DLT avanza el offset",
    "breaks key order": "y rompe el orden por key",
    "share groups are per-record work queues,": "los share groups son colas por registro,",
    "not ordered partitions": "no particiones ordenadas",
    "share groups are per-record work queues, not ordered": "los share groups son colas por registro,",
    "partitions": "no particiones ordenadas",
    "Source: reproducible companion lab outputs in results/ · green=native/copied, amber=manual, red=ordering risk": "Fuente: outputs reproducibles del companion en results/ · verde=nativo/copiado, ámbar=manual, rojo=riesgo de orden",
}


def translate_svg(source: Path, target: Path) -> None:
    text = source.read_text(encoding="utf-8")
    for english, spanish in sorted(SPANISH_SVG_TEXT.items(), key=lambda item: len(item[0]), reverse=True):
        text = text.replace(english, spanish)
    target.write_text(text, encoding="utf-8")


def cell_status(row: dict, key: str) -> tuple[str, str]:
    value = row[key]
    if key == "payload":
        return ("yes" if value == "copied" else "partial", value)
    if key == "replay":
        return ("native" if value.startswith("native") else "manual", value.split(";")[0])
    if key == "ordering":
        return ("risk", value)
    return ("info", value)


def write_svg(rows: list[dict], path: Path, mobile: bool) -> None:
    columns = [
        ("payload", "Payload copied"),
        ("replay", "Replay path"),
        ("ordering", "Ordering effect"),
    ]
    if mobile:
        width, row_h, x0, y0, label_w, col_w = 640, 210, 20, 95, 0, 190
    else:
        width, row_h, x0, y0, label_w, col_w = 1180, 120, 20, 95, 230, 285
    height = y0 + row_h * len(rows) + 45
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Measured dead-letter queue behavior across brokers</title>',
        '<desc id="desc">A matrix comparing payload preservation, replay path and ordering effects measured with the same poison message.</desc>',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
        '<text x="20" y="34" fill="#f8fafc" font-family="Inter,Arial,sans-serif" font-size="24" font-weight="700">What survived the poison-message experiment?</text>',
        '<text x="20" y="60" fill="#94a3b8" font-family="Inter,Arial,sans-serif" font-size="13">Same schema-invalid order payload · SQS/LocalStack, RabbitMQ 4, Kafka 4.4.0 · measured 2026-12-07</text>',
    ]
    header_fill = "#1e293b"
    colors = {"yes": "#22c55e", "native": "#22c55e", "manual": "#f59e0b", "risk": "#fb7185", "partial": "#f59e0b", "info": "#38bdf8"}

    if mobile:
        y = y0
        for row in rows:
            parts.append(f'<rect x="{x0}" y="{y}" width="{width-40}" height="{row_h-14}" rx="12" fill="#1e293b"/>')
            parts.append(f'<text x="{x0+16}" y="{y+28}" fill="#f8fafc" font-family="Inter,Arial,sans-serif" font-size="17" font-weight="700">{escape(row["system"])}</text>')
            parts.append(f'<text x="{x0+16}" y="{y+49}" fill="#93c5fd" font-family="Inter,Arial,sans-serif" font-size="12">{escape(row["shape"])}</text>')
            yy = y + 78
            for key, label in columns:
                status, text = cell_status(row, key)
                color = colors[status]
                parts.append(f'<circle cx="{x0+22}" cy="{yy-4}" r="5" fill="{color}"/>')
                parts.append(f'<text x="{x0+36}" y="{yy}" fill="#e2e8f0" font-family="Inter,Arial,sans-serif" font-size="12" font-weight="700">{escape(label)}</text>')
                wrapped = wrap(text, 58)
                for line in wrapped[:2]:
                    yy += 17
                    parts.append(f'<text x="{x0+36}" y="{yy}" fill="#cbd5e1" font-family="Inter,Arial,sans-serif" font-size="11">{escape(line)}</text>')
                yy += 20
            y += row_h
    else:
        for i, (_, label) in enumerate(columns):
            x = x0 + label_w + i * col_w
            parts.append(f'<rect x="{x}" y="75" width="{col_w-10}" height="34" rx="8" fill="{header_fill}"/>')
            parts.append(f'<text x="{x+14}" y="97" fill="#e2e8f0" font-family="Inter,Arial,sans-serif" font-size="12" font-weight="700">{escape(label)}</text>')
        y = y0
        for row in rows:
            parts.append(f'<rect x="{x0}" y="{y}" width="{label_w-15}" height="{row_h-14}" rx="10" fill="#1e293b"/>')
            parts.append(f'<text x="{x0+14}" y="{y+28}" fill="#f8fafc" font-family="Inter,Arial,sans-serif" font-size="16" font-weight="700">{escape(row["system"])}</text>')
            for line in wrap(row["shape"], 28)[:2]:
                yoff = y + 49 + (wrap(row["shape"], 28).index(line) * 15)
                parts.append(f'<text x="{x0+14}" y="{yoff}" fill="#93c5fd" font-family="Inter,Arial,sans-serif" font-size="11">{escape(line)}</text>')
            for i, (key, _) in enumerate(columns):
                x = x0 + label_w + i * col_w
                status, text = cell_status(row, key)
                color = colors[status]
                parts.append(f'<rect x="{x}" y="{y}" width="{col_w-10}" height="{row_h-14}" rx="10" fill="#0f172a" stroke="#334155"/>')
                parts.append(f'<circle cx="{x+18}" cy="{y+22}" r="6" fill="{color}"/>')
                yy = y + 42
                for line in wrap(text, 42)[:4]:
                    parts.append(f'<text x="{x+14}" y="{yy}" fill="#cbd5e1" font-family="Inter,Arial,sans-serif" font-size="11">{escape(line)}</text>')
                    yy += 15
            y += row_h
    parts.append(f'<text x="20" y="{height-15}" fill="#64748b" font-family="Inter,Arial,sans-serif" font-size="11">Source: reproducible companion lab outputs in results/ · green=native/copied, amber=manual, red=ordering risk</text>')
    parts.append('</svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


def wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


if __name__ == "__main__":
    main()
