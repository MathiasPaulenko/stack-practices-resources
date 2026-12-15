"""mitmproxy addon that mutates signed bytes and records the upstream outcome."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from mitmproxy import http, version


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class HmacProxyLab:
    def __init__(self) -> None:
        self.records = []
        self.output = Path(os.environ.get("HMAC_PROXY_LAB_OUTPUT", "results/proxy-lab.json"))

    def request(self, flow: http.HTTPFlow) -> None:
        case = flow.request.headers.get("x-lab-case", "")
        before_path = flow.request.path
        before_body = bytes(flow.request.content or b"")
        mutation = "none"
        if case == "whitespace-mutation":
            flow.request.content = before_body.replace(b'","qty"', b'", "qty"', 1)
            mutation = "insert one space in the JSON body without resigning"
        elif case == "plus-mutation":
            flow.request.path = before_path.replace("%20", "+")
            mutation = "rewrite %20 as + in the query without resigning"
        flow.request.headers.pop("x-lab-case", None)
        flow.metadata["hmac_lab"] = {
            "case": case,
            "mutation": mutation,
            "clientPath": before_path,
            "upstreamPath": flow.request.path,
            "clientBodySha256": sha256(before_body),
            "upstreamBodySha256": sha256(bytes(flow.request.content or b"")),
        }

    def response(self, flow: http.HTTPFlow) -> None:
        lab = flow.metadata.get("hmac_lab")
        if not lab or not flow.response:
            return
        try:
            upstream = json.loads(flow.response.content.decode("utf-8"))
        except Exception:
            upstream = {}
        self.records.append({
            **lab,
            "status": flow.response.status_code,
            "upstreamVerified": upstream.get("verified"),
            "upstreamCanonicalQuery": upstream.get("canonicalQuery"),
            "upstreamBodySha256Observed": upstream.get("bodySha256"),
        })
        self.write_output()

    def write_output(self) -> None:
        self.output.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "methodology": {
                "proxy": f"mitmproxy {version.VERSION}",
                "server": "proxy_lab_server.py",
                "note": "The client signs the original bytes. The proxy mutates bytes after signing and before upstream verification.",
            },
            "flows": self.records,
            "summary": {
                "flows": len(self.records),
                "accepted": sum(1 for row in self.records if row["status"] == 200),
                "rejected": sum(1 for row in self.records if row["status"] == 401),
                "pass": len(self.records) == 3 and [row["status"] for row in self.records] == [200, 401, 401],
            },
        }
        self.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


addons = [HmacProxyLab()]
