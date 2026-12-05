"""Count visitX methods in Oracle's javac TreeVisitor documentation.

The network is required because the dataset is intentionally derived from the
published interface documentation rather than copied numbers.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from http.client import IncompleteRead
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

VERSIONS = (8, 11, 17, 21, 26)


def url_for(version: int) -> str:
    if version == 8:
        return "https://docs.oracle.com/javase/8/docs/jdk/api/javac/tree/com/sun/source/tree/TreeVisitor.html"
    return (
        f"https://docs.oracle.com/en/java/javase/{version}/docs/api/"
        "jdk.compiler/com/sun/source/tree/TreeVisitor.html"
    )


def fetch(url: str) -> str:
    request = Request(url, headers={"User-Agent": "stack-practices-research/1.0"})
    try:
        return urlopen(request, timeout=30).read().decode("utf-8", "ignore")
    except IncompleteRead as exc:
        return exc.partial.decode("utf-8", "ignore")


def extract_methods(html: str) -> list[str]:
    return sorted(set(re.findall(r"\b(visit[A-Z][A-Za-z0-9]*)\s*\(", html)))


def main() -> int:
    rows = []
    for version in VERSIONS:
        url = url_for(version)
        methods = extract_methods(fetch(url))
        if not methods:
            raise RuntimeError(f"No visitX methods found for JDK {version}; check the parser")
        rows.append(
            {
                "jdk": version,
                "url": url,
                "visit_method_count": len(methods),
                "methods": methods,
            }
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "methodology": (
            "Download each Oracle TreeVisitor interface documentation page and count unique "
            "method names matching visit[A-Z][A-Za-z0-9]* followed by an opening parenthesis. "
            "The count is a simple interface-size proxy, not a count of Java language node kinds."
        ),
        "rows": rows,
    }
    out = OUTPUTS / "jdk-treevisitor-methods.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("JDK | visitX methods")
    print("--- | ---:")
    for row in rows:
        print(f"{row['jdk']} | {row['visit_method_count']}")
    print(f"Wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
