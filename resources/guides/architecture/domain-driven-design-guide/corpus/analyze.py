"""Corpus analysis of public DDD reference implementations.

Reads repos.yml (selection + qualitative coding), computes objective
counts from the cloned sources and writes one CSV row per repository.

Reproduce:
    1. Clone the six repositories listed in repos.yml into one folder,
       each at its pinned commit, using the clone_dir names.
    2. python analyze.py --repos-root <that folder> --out ../results/corpus-YYYYMMDD.csv

The qualitative columns (invariant_location, enforcement_style, ...)
are coded by hand at the pinned commit — see results/methodology.md.
"""
import argparse
import csv
import glob
import sys
from pathlib import Path

import yaml


def expand(root: Path, patterns: list[str]) -> list[Path]:
    files: set[Path] = set()
    for pattern in patterns:
        for match in glob.glob(str(root / pattern), recursive=True):
            path = Path(match)
            if path.is_file():
                files.add(path)
    return sorted(files)


def count_loc(files: list[Path]) -> int:
    total = 0
    for path in files:
        try:
            total += len(path.read_text(encoding="utf-8", errors="ignore").splitlines())
        except OSError:
            pass
    return total


def name_matches(files: list[Path], needle: str) -> int:
    needle = needle.lower()
    return sum(1 for f in files if needle in f.stem.lower())


def in_rules_dir(files: list[Path]) -> int:
    return sum(1 for f in files if "rules" in [p.lower() for p in f.parent.parts])


def analyze_repo(root: Path, spec: dict) -> dict:
    repo_root = root / spec["clone_dir"]
    source = expand(repo_root, spec["source_globs"])
    domain = expand(repo_root, spec["domain_globs"])
    tests = expand(repo_root, spec["test_globs"])
    domain_tests = expand(repo_root, spec["domain_test_globs"])

    src_loc = count_loc(source)
    dom_loc = count_loc(domain)
    return {
        "repo": spec["name"],
        "commit": spec["commit"][:10],
        "language": spec["language"],
        "architecture": spec["architecture"],
        "source_files": len(source),
        "source_loc": src_loc,
        "domain_files": len(domain),
        "domain_loc": dom_loc,
        "domain_share_pct": round(100 * dom_loc / src_loc, 1) if src_loc else 0,
        "test_files": len(tests),
        "domain_test_files": len(domain_tests),
        "domain_test_share_pct": round(100 * len(domain_tests) / len(tests), 1) if tests else 0,
        "event_files": name_matches(domain, "event"),
        "rule_files": len([f for f in domain if "rule" in f.stem.lower() or "rules" in [p.lower() for p in f.parent.parts]]),
        "invariant_location": spec["invariant_location"],
        "enforcement_style": spec["enforcement_style"],
        "boundary_mechanism": spec["boundary_mechanism"],
        "invariant_tests": spec["invariant_tests"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repos-root", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    config = yaml.safe_load((Path(__file__).parent / "repos.yml").read_text(encoding="utf-8"))
    rows = [analyze_repo(Path(args.repos_root), spec) for spec in config["repos"]]

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    for row in rows:
        print(
            f"{row['repo']:<42} domain {row['domain_share_pct']:>5}% of loc, "
            f"domain tests {row['domain_test_files']:>2}/{row['test_files']:<3} "
            f"({row['enforcement_style']})"
        )
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
