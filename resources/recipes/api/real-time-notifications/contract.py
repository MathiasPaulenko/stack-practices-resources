"""Shared replay and local-delivery contract for the notification lab."""

from collections.abc import Awaitable, Callable
from typing import Any


def compare_stream_ids(left: str, right: str) -> int:
    left_time, left_seq = (left.split("-") + ["0"])[:2]
    right_time, right_seq = (right.split("-") + ["0"])[:2]
    if int(left_time) != int(right_time):
        return -1 if int(left_time) < int(right_time) else 1
    if int(left_seq) != int(right_seq):
        return -1 if int(left_seq) < int(right_seq) else 1
    return 0


def is_stream_id(value: object) -> bool:
    if not isinstance(value, str) or "-" not in value:
        return False
    time_part, seq_part = value.split("-", 1)
    return time_part.isdigit() and seq_part.isdigit()


def replay_plan(entries: list[dict[str, Any]], last_seen: str | None) -> dict[str, Any]:
    if not last_seen:
        return {"status": "live", "entries": []}
    if not is_stream_id(last_seen):
        return {"status": "gap", "reason": "invalid-cursor", "entries": []}
    if last_seen == "0-0":
        return {"status": "replay", "entries": entries}
    if not entries:
        return {"status": "live", "entries": []}

    first_id = entries[0]["id"]
    if compare_stream_ids(last_seen, first_id) < 0:
        return {"status": "gap", "reason": "cursor-expired", "entries": []}

    missed = [entry for entry in entries if compare_stream_ids(entry["id"], last_seen) > 0]
    return {"status": "replay", "entries": missed}


class LocalDelivery:
    """Tracks local sockets by target and sends one encoded payload to matches."""

    def __init__(self) -> None:
        self.targets: dict[str, set[Any]] = {}

    def join(self, target: str, socket: Any) -> None:
        self.targets.setdefault(target, set()).add(socket)

    def leave(self, target: str, socket: Any) -> None:
        sockets = self.targets.get(target)
        if not sockets:
            return
        sockets.discard(socket)
        if not sockets:
            self.targets.pop(target, None)

    async def deliver(
        self,
        target: str,
        encoded: str,
        sender: Callable[[Any, str], Awaitable[None]],
    ) -> int:
        delivered = 0
        for socket in list(self.targets.get(target, set())):
            try:
                await sender(socket, encoded)
                delivered += 1
            except Exception:
                self.leave(target, socket)
        return delivered
