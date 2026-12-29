"""Reference implementation of the legacy invoice report behavior."""

import json
import os
import sys
import uuid
from datetime import datetime, timezone

DISCOUNT_RATES = {"standard": 0.0, "premium": 0.05, "vip": 0.15}
TAX_RATES = {"us": 0.07, "eu": 0.20, "latam": 0.16}


def round_half_up_cents(value: float) -> int:
    return int(value + 0.5)


def money(cents: int) -> str:
    return f"{cents / 100:.2f}"


def calculate_cents(invoice: dict) -> dict:
    customer_type = invoice.get("customer_type", "standard")
    region = invoice.get("region", "us")
    if customer_type not in DISCOUNT_RATES:
        return {"error": "unsupported customer_type"}
    if region not in TAX_RATES:
        return {"error": "unsupported region"}

    subtotal_cents = round_half_up_cents(float(invoice.get("subtotal", 0)) * 100)
    if subtotal_cents < 0:
        return {"error": "negative subtotal"}

    tax_exempt = bool(invoice.get("tax_exempt", False))
    rate = DISCOUNT_RATES[customer_type]
    if customer_type == "vip" and subtotal_cents >= 50000:
        rate += 0.05
    if region == "latam" and tax_exempt:
        rate += 0.01
    rate = min(rate, 0.18)

    discount_cents = round_half_up_cents(subtotal_cents * rate)
    taxable_cents = max(0, subtotal_cents - discount_cents)
    tax_cents = 0 if tax_exempt else round_half_up_cents(taxable_cents * TAX_RATES[region])
    total_cents = taxable_cents + tax_cents

    return {
        "customer_type": customer_type,
        "region": region,
        "subtotal_cents": subtotal_cents,
        "discount_cents": discount_cents,
        "tax_cents": tax_cents,
        "total_cents": total_cents,
    }


def status_for(total_cents: int) -> str:
    return "review" if total_cents >= 100000 else "approved"


def runtime_metadata() -> tuple[str, str]:
    trace_id = os.environ.get("REPORT_TRACE_ID", str(uuid.uuid4()))
    generated_at = os.environ.get(
        "REPORT_GENERATED_AT", datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    return trace_id, generated_at


def render_report(invoice: dict, trace_id: str | None = None, generated_at: str | None = None) -> str:
    if trace_id is None or generated_at is None:
        runtime_trace, runtime_date = runtime_metadata()
        trace_id = trace_id or runtime_trace
        generated_at = generated_at or runtime_date

    result = calculate_cents(invoice)
    lines = [
        "INVOICE REPORT",
        f"trace_id={trace_id}",
        f"generated_at={generated_at}",
    ]
    if "error" in result:
        lines.append(f"error={result['error']}")
    else:
        lines.extend(
            [
                f"customer_type={result['customer_type']}",
                f"region={result['region']}",
                f"subtotal={money(result['subtotal_cents'])}",
                f"discount={money(result['discount_cents'])}",
                f"tax={money(result['tax_cents'])}",
                f"total={money(result['total_cents'])}",
                f"status={status_for(result['total_cents'])}",
            ]
        )
    return "\n".join(lines) + "\n"


def main() -> int:  # pragma: no cover
    invoice = json.load(sys.stdin)
    sys.stdout.write(render_report(invoice))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
