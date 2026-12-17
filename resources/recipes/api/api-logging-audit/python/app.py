import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from audit_fastapi import (
    AuditContextMiddleware,
    AuditEventEmitter,
    JsonlAuditSink,
    audit_context,
    audit_emitter,
)

FIXED_TIMESTAMP = "2026-12-17T12:00:00.000Z"
VALID_AUTHORIZATION = "Bearer demo-user-42"
REFUNDED_CENTS = {"42": 0}


def deterministic_ids():
    count = 0

    def next_id():
        nonlocal count
        count += 1
        return f"00000000-0000-4000-8000-{count:012x}"

    return next_id


def build_emitter() -> AuditEventEmitter:
    out_dir = Path(os.environ.get("AUDIT_OUT_DIR", "../out/python"))
    sink = JsonlAuditSink(out_dir / "audit.jsonl")
    if os.environ.get("AUDIT_TEST_MODE") == "true":
        return AuditEventEmitter(
            "orders-api",
            sink,
            clock=lambda: FIXED_TIMESTAMP,
            id_generator=deterministic_ids(),
        )
    return AuditEventEmitter("orders-api", sink)


app = FastAPI(title="Audit event demo")
app.add_middleware(AuditContextMiddleware, emitter=build_emitter())


def actor_for(request: Request):
    if request.headers.get("authorization") == VALID_AUTHORIZATION:
        return {"type": "user", "id": "demo-user-42"}
    return {"type": "anonymous", "id": "anonymous"}


def http_details(request: Request, route_template: str, status_code: int):
    return {
        "method": request.method,
        "route_template": route_template,
        "status_code": status_code,
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/orders/{order_id}/refund")
async def refund_order(order_id: str, request: Request):
    payload = await request.json()
    emitter = audit_emitter(request)
    context = audit_context(request)
    actor = actor_for(request)
    route_template = "/orders/{order_id}/refund"

    if actor["type"] == "anonymous":
        emitter.emit(
            context,
            action="orders.refund",
            resource_type="order",
            resource_id=order_id,
            outcome="denied",
            actor=actor,
            http=http_details(request, route_template, 403),
            metadata={"reason": "missing_or_invalid_credentials"},
        )
        return JSONResponse(status_code=403, content={"detail": "forbidden"})

    amount_cents = int(payload.get("amount_cents", 0))
    client_metadata = payload.get("metadata", {})
    metadata = {
        "amount_cents": amount_cents,
        "reason": payload.get("reason", ""),
        "client_metadata": client_metadata,
    }

    if amount_cents > 100_000:
        metadata["failure_reason"] = "amount_exceeds_order_balance"
        emitter.emit(
            context,
            action="orders.refund",
            resource_type="order",
            resource_id=order_id,
            outcome="failure",
            actor=actor,
            http=http_details(request, route_template, 422),
            metadata=metadata,
        )
        return JSONResponse(status_code=422, content={"detail": "refund rejected"})

    previous_refunded_cents = REFUNDED_CENTS.get(order_id, 0)
    REFUNDED_CENTS[order_id] = previous_refunded_cents + amount_cents
    emitter.emit(
        context,
        action="orders.refund",
        resource_type="order",
        resource_id=order_id,
        outcome="success",
        actor=actor,
        http=http_details(request, route_template, 200),
        metadata=metadata,
        before={"refunded_cents": previous_refunded_cents},
        after={"refunded_cents": REFUNDED_CENTS[order_id]},
        changed_fields=["refunded_cents"],
    )
    return {"order_id": order_id, "refunded_cents": amount_cents}


@app.get("/orders/{order_id}/export")
def export_order(order_id: str, request: Request):
    emitter = audit_emitter(request)
    context = audit_context(request)
    actor = actor_for(request)
    route_template = "/orders/{order_id}/export"

    if actor["type"] == "anonymous":
        emitter.emit(
            context,
            action="orders.export",
            resource_type="order",
            resource_id=order_id,
            outcome="denied",
            actor=actor,
            http=http_details(request, route_template, 403),
            metadata={"reason": "missing_or_invalid_credentials"},
        )
        return JSONResponse(status_code=403, content={"detail": "forbidden"})

    emitter.emit(
        context,
        action="orders.export",
        resource_type="order",
        resource_id=order_id,
        outcome="success",
        actor=actor,
        http=http_details(request, route_template, 200),
        metadata={"format": "csv", "row_count": 3},
    )
    return {"order_id": order_id, "export_url": "/exports/order-42.csv"}
