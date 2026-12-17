"""FastAPI audit-event middleware and JSONL sink implementing audit-event/1."""

from __future__ import annotations

import hashlib
import json
import re
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

SCHEMA_VERSION = "audit-event/1"
GENESIS_HASH = "0" * 64
CORRELATION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")
ACTION_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
JWT_RE = re.compile(r"^eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
SENSITIVE_KEYS = {
    "password",
    "passwd",
    "secret",
    "token",
    "authorization",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "id_token",
    "client_secret",
    "private_key",
}


def canonical_json(value: Any) -> str:
    """Serialize JSON with sorted keys and no insignificant whitespace."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return (
        normalized in SENSITIVE_KEYS
        or normalized.endswith("_password")
        or normalized.endswith("_token")
        or normalized.endswith("_secret")
        or normalized.endswith("_api_key")
    )


def redact(value: Any, key: str = "") -> Any:
    """Return a copy with credentials replaced before serialization."""
    if is_sensitive_key(key):
        return "[REDACTED]"
    if isinstance(value, str) and JWT_RE.fullmatch(value):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(child_key): redact(child_value, str(child_key)) for child_key, child_value in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def normalize_correlation_id(value: str | None) -> str:
    if value and CORRELATION_RE.fullmatch(value):
        return value
    return str(uuid.uuid4())


def normalize_ip(value: str | None) -> str | None:
    if not value:
        return None
    if value in {"::1", "0:0:0:0:0:0:0:1", "::ffff:127.0.0.1"}:
        return "127.0.0.1"
    if value.startswith("::ffff:"):
        return value.removeprefix("::ffff:")
    return value


def request_client_ip(request: Request) -> str | None:
    direct = normalize_ip(request.client.host if request.client else None)
    if direct == "127.0.0.1":
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",", 1)[0].strip()
    return direct


@dataclass(frozen=True)
class AuditContext:
    correlation_id: str
    client_ip: str | None
    user_agent: str | None


class JsonlAuditSink:
    """Append hash-chained canonical JSON entries to a local JSONL file."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._sequence = 0
        self._previous_hash = GENESIS_HASH
        if self.path.exists():
            lines = [line for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
            if lines:
                last = json.loads(lines[-1])
                self._sequence = int(last["sequence"])
                self._previous_hash = str(last["entry_hash"])

    def append(self, event: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._sequence += 1
            chain_part = {
                "sequence": self._sequence,
                "previous_hash": self._previous_hash,
                "event": event,
            }
            entry_hash = sha256_hex(canonical_json(chain_part).encode("utf-8"))
            entry = {**chain_part, "entry_hash": entry_hash}
            with self.path.open("a", encoding="utf-8", newline="\n") as output:
                output.write(canonical_json(entry) + "\n")
            self._previous_hash = entry_hash
            return entry


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class AuditEventEmitter:
    """Build schema-shaped events and append them through a sink."""

    def __init__(
        self,
        service: str,
        sink: JsonlAuditSink,
        clock: Callable[[], str] | None = None,
        id_generator: Callable[[], str] | None = None,
    ):
        self.service = service
        self.sink = sink
        self.clock = clock or utc_now
        self.id_generator = id_generator or (lambda: str(uuid.uuid4()))

    def emit(
        self,
        context: AuditContext,
        action: str,
        resource_type: str,
        resource_id: str,
        outcome: str,
        actor: dict[str, str] | None = None,
        http: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        changed_fields: list[str] | None = None,
    ) -> dict[str, Any]:
        if not ACTION_RE.fullmatch(action):
            raise ValueError("action must be namespaced, for example orders.refund")
        if outcome not in {"success", "failure", "denied"}:
            raise ValueError("outcome must be success, failure or denied")

        event: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "event_id": self.id_generator(),
            "timestamp": self.clock(),
            "service": self.service,
            "actor": actor or {"type": "anonymous", "id": "anonymous"},
            "action": action,
            "resource": {"type": resource_type, "id": resource_id},
            "outcome": outcome,
            "correlation_id": context.correlation_id,
            "client_ip": context.client_ip,
            "user_agent": context.user_agent,
            "metadata": metadata or {},
        }
        if http is not None:
            event["http"] = http
        if before is not None:
            event["before"] = before
        if after is not None:
            event["after"] = after
        if changed_fields is not None:
            event["changed_fields"] = changed_fields
        return self.sink.append(redact(event))


class AuditContextMiddleware(BaseHTTPMiddleware):
    """Create the request context once; business code decides what is audited."""

    def __init__(self, app: Any, emitter: AuditEventEmitter):
        super().__init__(app)
        self.emitter = emitter

    async def dispatch(self, request: Request, call_next: Callable[..., Any]) -> Response:
        correlation_id = normalize_correlation_id(request.headers.get("x-correlation-id"))
        request.state.audit_context = AuditContext(
            correlation_id=correlation_id,
            client_ip=request_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
        request.state.audit_emitter = self.emitter
        response = await call_next(request)
        response.headers["X-Correlation-Id"] = correlation_id
        return response


def audit_context(request: Request) -> AuditContext:
    return request.state.audit_context


def audit_emitter(request: Request) -> AuditEventEmitter:
    return request.state.audit_emitter
