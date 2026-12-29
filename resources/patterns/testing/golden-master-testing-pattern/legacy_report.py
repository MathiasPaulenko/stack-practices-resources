"""Branchy pre-refactor invoice report kept as the characterization target."""

import json
import os
import sys
import uuid
from datetime import datetime, timezone


def runtime_metadata() -> tuple[str, str]:
    trace_id = os.environ.get("REPORT_TRACE_ID", str(uuid.uuid4()))
    generated_at = os.environ.get(
        "REPORT_GENERATED_AT", datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    return trace_id, generated_at


def calculate(invoice: dict) -> dict:
    customer_type = invoice.get("customer_type", "standard")
    region = invoice.get("region", "us")

    if customer_type == "standard":
        rate = 0.0
    elif customer_type == "premium":
        rate = 0.05
    elif customer_type == "vip":
        rate = 0.15
    else:
        return {"error": "unsupported customer_type"}

    if region == "us":
        tax_rate = 0.07
    elif region == "eu":
        tax_rate = 0.20
    elif region == "latam":
        tax_rate = 0.16
    else:
        return {"error": "unsupported region"}

    subtotal_cents = int(float(invoice.get("subtotal", 0)) * 100 + 0.5)
    if subtotal_cents < 0:
        return {"error": "negative subtotal"}

    if customer_type == "vip":
        if subtotal_cents >= 50000:
            rate = rate + 0.05
    if region == "latam":
        if invoice.get("tax_exempt", False):
            rate = rate + 0.01
    if rate > 0.18:
        rate = 0.18

    discount_cents = int(subtotal_cents * rate + 0.5)
    taxable_cents = subtotal_cents - discount_cents
    if taxable_cents < 0:
        taxable_cents = 0

    if invoice.get("tax_exempt", False):
        tax_cents = 0
    else:
        tax_cents = int(taxable_cents * tax_rate + 0.5)
    total_cents = taxable_cents + tax_cents

    return {
        "customer_type": customer_type,
        "region": region,
        "subtotal_cents": subtotal_cents,
        "discount_cents": discount_cents,
        "tax_cents": tax_cents,
        "total_cents": total_cents,
    }


def render_report(invoice: dict, trace_id: str | None = None, generated_at: str | None = None) -> str:
    if trace_id is None or generated_at is None:
        runtime_trace, runtime_date = runtime_metadata()
        trace_id = trace_id or runtime_trace
        generated_at = generated_at or runtime_date

    result = calculate(invoice)
    output = "INVOICE REPORT\n"
    output += f"trace_id={trace_id}\n"
    output += f"generated_at={generated_at}\n"
    if "error" in result:
        output += f"error={result['error']}\n"
        return output

    output += f"customer_type={result['customer_type']}\n"
    output += f"region={result['region']}\n"
    output += f"subtotal={result['subtotal_cents'] / 100:.2f}\n"
    output += f"discount={result['discount_cents'] / 100:.2f}\n"
    output += f"tax={result['tax_cents'] / 100:.2f}\n"
    output += f"total={result['total_cents'] / 100:.2f}\n"
    if result["total_cents"] >= 100000:
        output += "status=review\n"
    else:
        output += "status=approved\n"
    return output


def main() -> int:
    invoice = json.load(sys.stdin)
    sys.stdout.write(render_report(invoice))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
