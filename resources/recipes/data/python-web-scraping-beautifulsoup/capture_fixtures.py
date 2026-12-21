"""Capture the frozen HTML corpus used by run_corpus.py."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

FIXTURES_DIR = Path(__file__).parent / "fixtures"

REAL_SOURCES = {
    "scrapethissite-forms-page1": "https://www.scrapethissite.com/pages/forms/?page_num=1",
    "w3c-irregular": "https://www.w3.org/WAI/tutorials/tables/irregular/",
    "w3c-multi-level": "https://www.w3.org/WAI/tutorials/tables/multi-level/",
    "wikipedia-prime-ministers": "https://en.wikipedia.org/wiki/List_of_prime_ministers_of_the_United_Kingdom",
    "iana-service-ports": "https://www.iana.org/assignments/service-names-port-numbers/service-names-port-numbers.xhtml",
    "mdn-table-element": "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/table",
}

MINIMIZED_FIXTURES = {
    "minimized-unclosed-row": """<!doctype html><html><body>
<table>
<tr><th>Team</th><th>Wins</th><th>Losses
<tr><td>Boston</td><td>44</td><td>24
<tr><td>Buffalo</td><td>31</td><td>30
</table>
</body></html>
""",
    "minimized-missing-cells": """<!doctype html><html><body>
<table>
<tr><th>Team</th><th>Wins</th><th>Losses</th><th>OT losses</th></tr>
<tr><td>Boston</td><td>44</td><td>24</td></tr>
<tr><td>Buffalo</td><td>31</td><td>30</td><td>8</td></tr>
</table>
</body></html>
""",
    "minimized-duplicate-headers": """<!doctype html><html><body>
<table>
<tr><th>Date</th><th>Value</th><th>Value</th></tr>
<tr><td>2026-01-01</td><td>10</td><td>20</td></tr>
<tr><td>2026-01-02</td><td>11</td><td>21</td></tr>
</table>
</body></html>
""",
    "minimized-repeated-header-rows": """<!doctype html><html><body>
<table>
<tr><th>Team</th><th>Wins</th><th>Losses</th></tr>
<tr><td>Boston</td><td>44</td><td>24</td></tr>
<tr><td>Buffalo</td><td>31</td><td>30</td></tr>
<tr><th>Team</th><th>Wins</th><th>Losses</th></tr>
<tr><td>Edmonton</td><td>28</td><td>32</td></tr>
<tr><td>Calgary</td><td>27</td><td>33</td></tr>
</table>
</body></html>
""",
    "minimized-nested-layout": """<!doctype html><html><body>
<table class="layout"><tr><td>Navigation</td><td>
<table class="data">
<tr><th>Team</th><th>Wins</th><th>Losses</th></tr>
<tr><td>Boston</td><td>44</td><td>24</td></tr>
<tr><td>Buffalo</td><td>31</td><td>30</td></tr>
</table>
</td></tr></table>
</body></html>
""",
    "minimized-invalid-spans": """<!doctype html><html><body>
<table>
<tr><th>Team</th><th colspan="bad">Results</th><th>Notes</th></tr>
<tr><td rowspan="0">Boston</td><td>W</td><td>44 wins</td><td>first</td></tr>
<tr><td>L</td><td>24 losses</td><td>second</td></tr>
</table>
</body></html>
""",
    "minimized-latin1-no-charset": """<!doctype html><html><body>
<table>
<tr><th>Equipo</th><th>Ciudad</th></tr>
<tr><td>Atlético</td><td>Málaga</td></tr>
<tr><td>Real</td><td>Sevilla</td></tr>
</table>
</body></html>
""",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def write_sidecar(fixture_id: str, payload: dict) -> None:
    path = FIXTURES_DIR / f"{fixture_id}.source.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def capture_real(refresh: bool) -> None:
    session = requests.Session()
    session.headers.update({"User-Agent": "stack-practices-table-corpus/1.0"})
    for fixture_id, url in REAL_SOURCES.items():
        output = FIXTURES_DIR / f"{fixture_id}.html"
        if output.exists() and not refresh:
            print(f"skip {fixture_id} (already captured)")
            continue
        response = session.get(url, timeout=30)
        response.raise_for_status()
        output.write_bytes(response.content)
        write_sidecar(
            fixture_id,
            {
                "kind": "real",
                "url": response.url,
                "capturedAt": utc_now(),
                "contentType": response.headers.get("content-type", ""),
                "byteLength": len(response.content),
            },
        )
        print(f"captured {fixture_id}: {len(response.content)} bytes")


def write_minimized(refresh: bool) -> None:
    for fixture_id, html in MINIMIZED_FIXTURES.items():
        output = FIXTURES_DIR / f"{fixture_id}.html"
        if output.exists() and not refresh:
            print(f"skip {fixture_id} (already captured)")
            continue
        encoding = "latin-1" if fixture_id == "minimized-latin1-no-charset" else "utf-8"
        output.write_bytes(html.encode(encoding))
        write_sidecar(
            fixture_id,
            {
                "kind": "minimized",
                "url": None,
                "capturedAt": utc_now(),
                "contentType": "text/html" if encoding == "latin-1" else "text/html; charset=utf-8",
                "byteLength": output.stat().st_size,
                "note": "Small reproduction preserving only the failure-causing table structure.",
            },
        )
        print(f"wrote {fixture_id}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="replace frozen fixture bytes")
    args = parser.parse_args()
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    capture_real(args.refresh)
    write_minimized(args.refresh)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
