#!/usr/bin/env python3
"""Heuristic completeness checker for Markdown bug reports.

The score is a pre-submit quality gate, not proof that a bug is valid. It checks
whether the report carries the evidence a maintainer needs before triage.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

SECRET_PATTERNS = [
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]{20,}", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(password|passwd|api[_-]?key|secret|access[_-]?token|session[_-]?token)\s*[:=]\s*[^\s`<>{}\[\]]{4,}"),
    re.compile(r"(?im)^\s*(cookie|authorization)\s*:\s*\S+", re.IGNORECASE),
]

PLACEHOLDER_PATTERNS = [
    re.compile(r"\[e\.g\.,?[^\]]*\]", re.IGNORECASE),
    re.compile(r"\[(?:\.\.\.|todo|tbd|fill[^\]]*)\]", re.IGNORECASE),
    re.compile(r"(?<!!)\[(?!\s\]|x\]|X\])[^\]\n]{8,120}\](?!\()"),
    re.compile(r"'{1,3}\.\.\.'{1,3}"),
    re.compile(r"\bTODO\b|\bTBD\b", re.IGNORECASE),
]

SECTION_ALIASES = {
    "summary": {"summary", "what happened", "description", "problem", "resumen", "descripcion", "problema"},
    "steps": {"steps to reproduce", "reproduction steps", "repro steps", "how to reproduce", "what did you do", "pasos para reproducir", "pasos de reproduccion", "como reproducir"},
    "expected": {"expected behavior", "expected result", "expected", "what did you expect to happen", "comportamiento esperado", "resultado esperado", "esperado"},
    "actual": {"actual behavior", "actual result", "actual", "what actually happened", "comportamiento actual", "resultado actual"},
    "environment": {"environment", "system info", "system information", "setup", "entorno", "informacion del sistema"},
    "introduced": {"introduced in", "regression", "version introduced", "introducido en", "regresion", "version introducida"},
    "evidence": {"evidence", "logs", "logs and evidence", "attachments", "screenshots", "evidencia", "registros", "adjuntos", "capturas"},
    "context": {"additional context", "context", "notes", "contexto adicional", "contexto", "notas"},
    "severity": {"severity", "impact", "severidad", "impacto"},
}

VAGUE_TITLES = {
    "bug",
    "error",
    "does not work",
    "doesn't work",
    "not working",
    "broken",
    "issue",
    "help",
    "fallo",
    "no funciona",
    "roto",
    "ayuda",
}


def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def normalize_heading(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9 ]", "", ascii_text).strip()


def parse_markdown(text: str) -> tuple[str, dict[str, str]]:
    title = ""
    sections: dict[str, str] = {}
    current = ""
    buffer: list[str] = []

    def flush() -> None:
        if current:
            sections[current] = "\n".join(buffer).strip()

    for line in text.splitlines():
        heading = re.match(r"^(#{1,4})\s+(.+?)\s*#*\s*$", line)
        if heading:
            flush()
            name = normalize_heading(heading.group(2))
            current = name
            if heading.group(1) == "#" and not title:
                title = heading.group(2).strip()
            buffer = []
        else:
            buffer.append(line)
    flush()
    return title, sections


def canonical_sections(sections: dict[str, str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for key, aliases in SECTION_ALIASES.items():
        for name, body in sections.items():
            compact = re.sub(r"\s+", " ", name).strip()
            if compact in aliases and body:
                result[key] = body
                break
    return result


def meaningful_len(text: str) -> int:
    text = strip_html_comments(text)
    text = re.sub(r"https?://\S+", "", text)
    return len(re.sub(r"\s+", " ", text).strip())


def numbered_step_count(text: str) -> int:
    return len(re.findall(r"(?im)^\s*\d+[.)]\s+\S", strip_html_comments(text)))


def bullet_count(text: str) -> int:
    return len(re.findall(r"(?im)^\s*[-*]\s+\S", strip_html_comments(text)))


def has_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def evaluate(text: str) -> tuple[int, list[tuple[str, bool, str]], list[str], list[str]]:
    title, raw_sections = parse_markdown(text)
    sections = canonical_sections(raw_sections)
    whole = strip_html_comments(text)
    lower = whole.lower()

    checks: list[tuple[str, bool, str]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append((name, passed, detail))

    summary = sections.get("summary", "")
    add(
        "summary is specific",
        meaningful_len(summary) >= 40 and not has_any(summary, [r"\bdoesn'?t work\b", r"\bbroken\b$"]),
        "summary missing, too thin, or only says that something is broken",
    )

    steps = sections.get("steps", "")
    step_count = numbered_step_count(steps)
    add(
        "reproduction has at least two ordered actions",
        step_count >= 2 or (step_count >= 1 and bullet_count(steps) >= 2),
        "steps are missing or are not an ordered sequence",
    )

    expected = sections.get("expected", "")
    actual = sections.get("actual", "")
    add(
        "expected and actual behavior are separate",
        meaningful_len(expected) >= 15 and meaningful_len(actual) >= 15,
        "expected/actual behavior is missing or merged into a vague description",
    )

    environment = sections.get("environment", "") + "\n" + sections.get("introduced", "")
    env_signals = [
        r"\bos\b|windows|macos|linux|ubuntu|ios|android",
        r"browser|chrome|firefox|safari|edge",
        r"v?\d+\.\d+(?:\.\d+)?|build|commit|release",
        r"production|staging|local|development|qa|preview|producci[oó]n|desarrollo|preproducci[oó]n",
    ]
    env_hits = sum(1 for pattern in env_signals if re.search(pattern, environment, re.IGNORECASE))
    add(
        "environment and version are concrete",
        env_hits >= 2,
        "environment lacks at least two concrete signals such as OS, runtime/browser, version, or deployment target",
    )

    add(
        "frequency or intermittency is stated",
        has_any(lower, [r"\bfrequency\b", r"\balways\b", r"\bevery time\b", r"\bintermittent\b", r"\boccasionally\b", r"\b\d+\s*(?:of|/|de)\s*\d+\b", r"\bonce\b", r"\bfrecuencia\b", r"\bsiempre\b", r"\bcada vez\b", r"\bintermitente\b", r"\bocasionalmente\b", r"\buna vez\b"]),
        "frequency is absent; even 'once' or 'unknown' is useful when explicit",
    )

    evidence = sections.get("evidence", "")
    evidence_text = evidence + "\n" + sections.get("actual", "")
    evidence_signals = [
        r"screenshot|recording|video|attached|attachment|captura|grabaci[oó]n|adjunto",
        r"stack trace|traceback|exception|error\s*:|traza|excepci[oó]n",
        r"request[_ -]?id|trace[_ -]?id|correlation[_ -]?id",
        r"```",
        r"\bhar\b|console|network|consola|red",
    ]
    add(
        "evidence travels with the report",
        meaningful_len(evidence_text) >= 30 and has_any(evidence_text, evidence_signals),
        "no concrete evidence, log, screenshot reference, request ID, or copied error is present",
    )

    context = sections.get("context", "") + "\n" + sections.get("severity", "") + "\n" + whole
    add(
        "impact or workaround is explicit",
        has_any(context, [r"\bimpact\b", r"\bworkaround\b", r"\bblocks?\b", r"\bcannot\b", r"\bno workaround\b", r"\bimpacto\b", r"\bsoluci[oó]n alternativa\b", r"\bbloquea\b", r"\bno se puede\b", r"\bsin soluci[oó]n alternativa\b"]),
        "impact and workaround are absent; say 'no workaround' explicitly when that is the case",
    )

    introduced = sections.get("introduced", "") + "\n" + sections.get("context", "")
    add(
        "regression boundary is addressed",
        has_any(introduced, [r"introduced|regression|worked in|first saw|first observed|unknown|not sure|since v?\d|introducido|regresi[oó]n|funcionaba en|primera vez|desconocido|no estoy seguro|desde v?\d"]),
        "the report does not say when the bug started or explicitly mark that as unknown",
    )

    placeholders = [p.pattern for p in PLACEHOLDER_PATTERNS if p.search(whole)]
    angle_placeholders = re.findall(r"<([a-z][a-z0-9 -]{2,40})>", whole, flags=re.IGNORECASE)
    add(
        "placeholders are replaced",
        not placeholders and not angle_placeholders,
        "template placeholders or TODO markers remain in the report",
    )

    normalized_title = re.sub(r"^\[bug\]\s*", "", title.lower()).strip(" :")
    title_is_vague = normalized_title in VAGUE_TITLES or len(normalized_title) < 15
    add(
        "title carries symptom and context",
        bool(title) and not title_is_vague and len(title) <= 140,
        "title is missing, vague, or too long to survive a triage queue",
    )

    secret_hits = sorted({p.pattern for p in SECRET_PATTERNS if p.search(whole)})
    emails = sorted(set(re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", whole)))

    warnings = [detail for _, passed, detail in checks if not passed]
    if emails:
        warnings.append("email addresses present; confirm they are meant to be public")
    if secret_hits:
        warnings.append("possible credential, token, cookie, or private key material detected")

    score = sum(1 for _, passed, _ in checks if passed)
    return score, checks, warnings, secret_hits


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint a Markdown bug report before filing it.")
    parser.add_argument("report", type=Path, help="Markdown bug report to inspect")
    parser.add_argument("--min-score", type=int, default=8, help="minimum passing score out of 10 (default: 8)")
    args = parser.parse_args()

    text = args.report.read_text(encoding="utf-8")
    score, checks, warnings, secret_hits = evaluate(text)
    placeholder_failed = any(name == "placeholders are replaced" and not ok for name, ok, _ in checks)
    passed = score >= args.min_score and not secret_hits and not placeholder_failed
    verdict = "PASS" if passed else "FAIL"

    report_name = args.report.as_posix()
    print(f"{verdict} {report_name} — score {score}/10 (threshold {args.min_score})")
    for name, ok, detail in checks:
        mark = "ok" if ok else "missing"
        print(f"- {mark}: {name}")
    if warnings:
        print("warnings:")
        for warning in warnings:
            print(f"- {warning}")
    print(f"exit code {0 if passed else 1}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
