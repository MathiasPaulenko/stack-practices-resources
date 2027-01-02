from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from edge_simulator import run_probe


def transcript_blocks(transcript: str) -> list[str]:
    return [block for block in transcript.strip().split("\n\n") if block.startswith(">")]


def test_probe_reuses_static_asset_across_tracking_query_order():
    transcript, _ = run_probe()
    blocks = transcript_blocks(transcript)

    assert "< x-cache: MISS" in blocks[0]
    assert "< x-cache: HIT" in blocks[1]
    assert "< x-cache: HIT" in blocks[2]
    assert "< x-cache: HIT" in blocks[3]
    assert "< age: 3" in blocks[3]


def test_probe_bypasses_session_cookie_and_separates_versioned_path():
    transcript, origin_fetches = run_probe()
    blocks = transcript_blocks(transcript)

    assert "cookie=session=abc123" in blocks[4]
    assert "< x-cache: BYPASS" in blocks[4]
    assert "< x-cache: MISS" in blocks[5]
    assert "< x-cache: HIT" in blocks[6]
    assert origin_fetches == ["/assets/app.v1.js", "/assets/app.v1.js", "/assets/app.v2.js"]


def test_transcript_is_stable():
    first, _ = run_probe()
    second, _ = run_probe()
    assert first == second
    assert re.search(r"# origin-fetches: 3", first)
