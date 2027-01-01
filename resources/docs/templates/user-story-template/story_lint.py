#!/usr/bin/env python3
"""Heuristic completeness checker for user stories in English or Spanish."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

CHECK_LABELS = {
    "en": {
        "role_is_specific": "The role names a concrete user or consumer",
        "goal_is_outcome": "The goal is an outcome, not an implementation task",
        "benefit_is_explicit": "The story explains why the outcome matters",
        "confirmation_present": "Acceptance criteria or confirmation is present",
        "criterion_is_testable": "At least one criterion is observable or measurable",
        "negative_or_edge_path_present": "A negative, error, boundary, or permission path is considered",
        "nonfunctional_constraint_addressed": "Relevant non-functional constraints are stated or marked absent",
        "scope_boundary_present": "The story has an explicit scope boundary",
        "placeholders_replaced": "Template placeholders have been replaced",
        "implementation_details_stay_out": "Implementation details stay out of the story statement",
    },
    "es": {
        "role_is_specific": "El rol nombra un usuario o consumidor concreto",
        "goal_is_outcome": "El objetivo es un resultado, no una tarea de implementación",
        "benefit_is_explicit": "La historia explica por qué importa el resultado",
        "confirmation_present": "Hay criterios de aceptación o confirmación",
        "criterion_is_testable": "Al menos un criterio es observable o medible",
        "negative_or_edge_path_present": "Se considera un camino negativo, de error, límite o permisos",
        "nonfunctional_constraint_addressed": "Las restricciones no funcionales relevantes están declaradas o marcadas como ausentes",
        "scope_boundary_present": "La historia tiene un límite de alcance explícito",
        "placeholders_replaced": "Los placeholders de la plantilla fueron reemplazados",
        "implementation_details_stay_out": "Los detalles de implementación no están dentro del enunciado",
    },
}

GENERIC_ROLES = {
    "user",
    "a user",
    "an user",
    "usuario",
    "una usuaria",
    "un usuario",
    "person",
    "persona",
    "admin",
    "administrator",
    "administrador",
    "administradora",
    "developer",
    "desarrollador",
    "desarrolladora",
    "team member",
    "miembro del equipo",
}

IMPLEMENTATION_VERBS = re.compile(
    r"\b(use|using|implement|implementar|rewrite|reescribir|migrate|migrar|install|instalar|"
    r"configure|configurar|create table|crear tabla|add column|agregar columna|añadir columna)\b",
    re.IGNORECASE,
)

TECH_TERMS = re.compile(
    r"\b(api|endpoint|database|base de datos|db\b|sql\b|table\b|tabla\b|schema\b|orm\b|react\b|vue\b|"
    r"angular\b|jquery\b|framework\b|library\b|biblioteca\b|microservice|microservicio|kubernetes|docker|"
    r"firebase|apns\b|fcm\b|controller\b|controlador\b|backend\b|frontend\b|front-end\b|back-end\b)\b",
    re.IGNORECASE,
)

ACCEPTANCE_RE = re.compile(
    r"\b(acceptance criteria|acceptance criterion|confirmation|criterios de aceptación|criterio de aceptación|"
    r"condiciones de aceptación|done when|se considera hecha cuando)\b",
    re.IGNORECASE,
)

NEGATIVE_RE = re.compile(
    r"\b(error\w*|inv[áa]lid\w*|unauthori[sz]ed|forbidden|permis\w*|denied|empty|vac[íi]\w*|missing|"
    r"faltante\w*|offline|sin conexión|duplicat\w*|duplicad\w*|boundary|l[íi]mite\w*|edge case|caso l[íi]mite|"
    r"fails?|falla\w*|fallo\w*|rejects?|rechaza\w*|expired\w*|expirad\w*|timeout|tiempo de espera)\b",
    re.IGNORECASE,
)

NONFUNCTIONAL_RE = re.compile(
    r"\b(performance|rendimiento|latency|latencia|p95\b|p99\b|availability|"
    r"disponibilidad|security|seguridad|accessibility|accesibilidad|wcag\b|privacy|privacidad|compliance|"
    r"cumplimiento|encrypted|cifrad|audit|auditoría|auditoria|rate limit|límite de peticiones)\b",
    re.IGNORECASE,
)

TIMED_CONSTRAINT_RE = re.compile(
    r"\b(?:within|in under|under|at most|no more than|dentro de|en menos de|como máximo)\s+"
    r"(?:los\s+|las\s+|el\s+|la\s+)?\d+(?:[.,]\d+)?\s*"
    r"(?:ms|milliseconds?|segundos?|seconds?|minutes?|minutos?|hours?|horas?|days?|días?)\b",
    re.IGNORECASE,
)

SCOPE_RE = re.compile(
    r"\b(out of scope|non-goal|non goal|not included|excluded|fuera de alcance|no incluye|excluido|excluye|"
    r"no objetivo)\b",
    re.IGNORECASE,
)

PLACEHOLDER_RE = re.compile(
    r"(\[[^\]\n]{3,80}\](?!\()|\.\.\.|TODO\b|TBD\b|<[^>\n]{2,60}>)",
    re.IGNORECASE,
)

GWT_RE = re.compile(
    r"\b(given\s+.+\s+when\s+.+\s+then|dado\s+.+\s+cuando\s+.+\s+entonces)\b",
    re.IGNORECASE | re.DOTALL,
)

MEASURABLE_RE = re.compile(
    r"(\b\d+(?:\.\d+)?\s?(?:%|ms|s\b|sec|seconds?|minutes?|minutos?|hours?|horas?|days?|días?)\b|"
    r"\b(?:at least|at most|exactly|no more than|como máximo|como mínimo|al menos|exactamente)\b|"
    r"\b(?:must|debe|can|puede|shows?|muestra|returns?|devuelve|receives?|recibe|exists?|existe|available|disponible)\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class StoryParts:
    role: str
    goal: str
    benefit: str
    statement: str


@dataclass(frozen=True)
class LintResult:
    score: int
    max_score: int
    checks: dict[str, bool]
    story: StoryParts | None
    blocking_failures: list[str]

    @property
    def passed(self) -> bool:
        return self.score >= 8 and not self.blocking_failures


def clean_markup(text: str) -> str:
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    return text.replace("’", "'").replace("“", '"').replace("”", '"')


def clean_line(line: str) -> str:
    line = re.sub(r"^\s{0,3}#{1,6}\s*", "", line)
    line = re.sub(r"^\s*[-*+>]\s*", "", line)
    return line.strip()


def role_looks_like_actor(role: str) -> bool:
    return bool(
        re.search(
            r"\b(user|usuario|person|persona|people|developer|desarrollador|manager|member|miembro|engineer|admin|administrator|"
            r"applicant|editor|writer|maintainer|customer|cliente|consumer|buyer|team|pm\b|human|operator|stakeholder|owner|"
            r"architect|designer|tester|student|journalist|researcher|starter)\b",
            role,
            re.IGNORECASE,
        )
    )


def extract_story_parts(text: str) -> StoryParts | None:
    cleaned = clean_markup(text)
    lines = [clean_line(line) for line in cleaned.splitlines()]
    candidates: list[str] = []
    story_start = re.compile(r"\b(?:as\s+an?|como)\b", re.IGNORECASE)
    benefit_start = re.compile(r"\b(?:so\s+(?:that|i\s+can|we\s+can)|para(?:\s+poder)?)\b", re.IGNORECASE)
    verb_start = re.compile(r"\b(?:i\s+(?:want|need|would like)|quiero|necesito|me\s+gustaría)\b", re.IGNORECASE)
    for index, line in enumerate(lines[:40]):
        start_match = story_start.search(line)
        if not start_match:
            continue
        if not verb_start.search(line[start_match.end() :]) and start_match.start() > 12:
            continue
        candidate = line
        if benefit_start.search(candidate):
            candidates.append(candidate)
            continue
        for following in lines[index + 1 : index + 7]:
            if not following or re.match(
                r"^(acceptance criteria|criterios de aceptación|tasks?|definition of done)\b",
                following,
                re.IGNORECASE,
            ):
                break
            candidate = f"{candidate} {following}"
            if benefit_start.search(candidate):
                candidates.append(candidate)
                break
    parsed: list[StoryParts] = []
    for candidate in candidates:
        match = re.search(
            r"\bas\s+an?\s+(?P<role>.+?)\s*,?\s*\b(?P<verb>i\s+(?:want|need|would like))\s+(?P<goal>.+?)\s*,?\s*\bso\s+(?P<benefit>(?:that|i\s+can|we\s+can)\s+.+)$",
            candidate,
            re.IGNORECASE,
        )
        if not match:
            match = re.search(
                r"\bcomo\s+(?P<role>.+?)\s*,?\s*\b(?P<verb>quiero|necesito|me\s+gustaría)\s+(?P<goal>.+?)\s*,?\s*\bpara\s+(?P<benefit>(?:poder\s+)?.+)$",
                candidate,
                re.IGNORECASE,
            )
        if not match:
            continue
        role = re.sub(r"\s+", " ", match.group("role")).strip(" ,:;-")
        goal = re.sub(r"\s+", " ", f"{match.group('verb')} {match.group('goal')}").strip(" ,:;-")
        benefit = re.sub(r"\s+", " ", match.group("benefit")).strip(" ,:;-")
        benefit = re.split(
            r"(?<=[.!?])\s+(?:acceptance criteria|tasks?|definition of done)\b",
            benefit,
            flags=re.IGNORECASE,
        )[0].strip()
        if role and goal and benefit:
            parsed.append(StoryParts(role=role, goal=goal, benefit=benefit, statement=candidate.strip()))
    if not parsed:
        return None
    for parts in parsed:
        if role_looks_like_actor(parts.role):
            return parts
    return parsed[0]


def acceptance_section(text: str) -> str:
    match = re.search(
        r"(?im)^\s{0,3}(?:#{1,6}\s*)?(?:acceptance criteria|criterios de aceptación|confirmation|done when|se considera hecha cuando)\s*:?\s*$",
        text,
    )
    if not match:
        match = re.search(
            r"(?im)^\s{0,3}(?:#{1,6}\s*)?(?:acceptance criteria|criterios de aceptación|confirmation|done when)\s*:",
            text,
        )
    if not match:
        return ""
    remainder = text[match.end() :]
    next_heading = re.search(r"(?m)^\s{0,3}#{1,6}\s+\S", remainder)
    end = match.end() + (next_heading.start() if next_heading else min(len(remainder), 2500))
    return text[match.end() : end]


def contains_placeholder(text: str) -> bool:
    without_html = re.sub(
        r"</?(?:a|br|code|div|em|img|kbd|li|ol|p|pre|span|strong|table|td|th|tr|ul)\b[^>]*>",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    for match in PLACEHOLDER_RE.finditer(without_html):
        token = match.group(0)
        if token.startswith("["):
            inner = token[1:-1].strip()
            if re.fullmatch(r"[A-Z][A-Z0-9 -]{1,15}", inner):
                continue
        return True
    return False


def evaluate_story(text: str) -> LintResult:
    story = extract_story_parts(text)
    normalized_role = re.sub(r"^(a|an|el|la|un|una)\s+", "", (story.role if story else "").lower()).strip()
    role_is_specific = (
        bool(story)
        and len(normalized_role) >= 8
        and normalized_role not in GENERIC_ROLES
        and normalized_role != "user"
    )
    goal_text = story.goal if story else ""
    statement_text = story.statement if story else ""
    section = acceptance_section(text)
    ac_present = bool(ACCEPTANCE_RE.search(text))
    testable = bool(section) and bool(
        GWT_RE.search(section)
        or re.search(r"(?m)^\s*[-*+]\s+\[[ xX]\]\s+\S", section)
        or MEASURABLE_RE.search(section)
    )
    nonfunctional_present = (
        bool(NONFUNCTIONAL_RE.search(text))
        or bool(TIMED_CONSTRAINT_RE.search(text))
        or bool(
            re.search(
                r"(?im)^\s{0,3}(?:#{1,6}\s*)?(?:non-functional|no funcionales|constraints?|restricciones)\b[^\n]*\n\s*(?:none|n/a|ninguna)",
                text,
            )
        )
    )
    negative_text = section if section else text
    checks = {
        "role_is_specific": role_is_specific,
        "goal_is_outcome": bool(story) and len(goal_text) >= 14 and not IMPLEMENTATION_VERBS.search(goal_text),
        "benefit_is_explicit": bool(story) and len(story.benefit) >= 14,
        "confirmation_present": ac_present,
        "criterion_is_testable": testable,
        "negative_or_edge_path_present": bool(NEGATIVE_RE.search(negative_text)),
        "nonfunctional_constraint_addressed": nonfunctional_present,
        "scope_boundary_present": bool(SCOPE_RE.search(text)),
        "placeholders_replaced": not contains_placeholder(text),
        "implementation_details_stay_out": bool(story) and not TECH_TERMS.search(statement_text),
    }
    blocking = ["placeholders_replaced"] if not checks["placeholders_replaced"] else []
    return LintResult(score=sum(checks.values()), max_score=len(checks), checks=checks, story=story, blocking_failures=blocking)


def format_result(result: LintResult, path: str, lang: str = "en") -> str:
    labels = CHECK_LABELS.get(lang, CHECK_LABELS["en"])
    status = "PASS" if result.passed else "FAIL"
    lines = [f"{path}: {status} ({result.score}/{result.max_score})"]
    if result.story:
        lines.append(f"role: {result.story.role}")
        lines.append(f"goal: {result.story.goal}")
        lines.append(f"benefit: {result.story.benefit}")
    else:
        lines.append("story statement: not detected")
    for key, passed in result.checks.items():
        mark = "ok" if passed else "missing"
        suffix = " (blocking)" if key in result.blocking_failures else ""
        lines.append(f"[{mark}] {key}: {labels[key]}{suffix}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint a Markdown user story.")
    parser.add_argument("paths", nargs="+", help="Markdown files to check")
    parser.add_argument("--lang", choices=["en", "es"], default="en")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args(argv)

    exit_code = 0
    json_rows = []
    for raw_path in args.paths:
        path = Path(raw_path)
        text = path.read_text(encoding="utf-8")
        result = evaluate_story(text)
        if not result.passed:
            exit_code = 1
        if args.json:
            json_rows.append(
                {
                    "path": str(path),
                    "passed": result.passed,
                    "score": result.score,
                    "max_score": result.max_score,
                    "checks": result.checks,
                    "blocking_failures": result.blocking_failures,
                    "story": None
                    if result.story is None
                    else {
                        "role": result.story.role,
                        "goal": result.story.goal,
                        "benefit": result.story.benefit,
                    },
                }
            )
        else:
            print(format_result(result, str(path), args.lang))
            print()
    if args.json:
        print(json.dumps(json_rows, indent=2, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
