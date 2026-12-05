from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify

DEFAULT_HEARTBEAT_PATH = Path(__file__).resolve().parent / "outputs" / "scheduler-heartbeat.json"


def create_app() -> Flask:
    app = Flask(__name__)
    heartbeat_path = Path(os.environ.get("SCHEDULER_HEARTBEAT_PATH", str(DEFAULT_HEARTBEAT_PATH)))
    max_age_seconds = int(os.environ.get("SCHEDULER_HEARTBEAT_MAX_AGE", "30"))

    @app.get("/health/scheduler")
    def scheduler_health():
        try:
            payload = json.loads(heartbeat_path.read_text(encoding="utf-8"))
            observed_at = datetime.fromisoformat(payload["observed_at"]).astimezone(timezone.utc)
        except (OSError, KeyError, ValueError, json.JSONDecodeError):
            return jsonify({"status": "unhealthy", "reason": "heartbeat missing or invalid"}), 503

        age_seconds = (datetime.now(timezone.utc) - observed_at).total_seconds()
        healthy = age_seconds <= max_age_seconds
        body = {
            "status": "healthy" if healthy else "unhealthy",
            "heartbeat_age_seconds": round(age_seconds, 3),
            "scheduler_pid": payload.get("pid"),
        }
        return jsonify(body), 200 if healthy else 503

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
