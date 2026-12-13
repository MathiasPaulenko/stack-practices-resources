from pathlib import Path

from validate_spec import validate_markdown


MINIMAL_VALID_SPEC = """# Technical Specification: Order Import Recovery

| Field | Value |
|---|---|
| Status | approved |
| Version | 1.0 |
| Owner | Maya Chen |
| Reviewers | Priya Shah, Tomás Vega |
| Approval date | 2026-01-20 |
| Requirements source | PRODUCT-4821 |

## 1. Context and Scope

Order imports sometimes stop after a partially applied batch. This spec covers recovery for CSV imports in the Orders service. It does not change the public import API.

## 2. Goals and Non-Goals

### Goals

- Resume failed imports without duplicating confirmed orders.

### Non-Goals

- Replacing the CSV format.
- Building a generic data-integration platform.

## 3. Requirements

### Functional requirements

| ID | Requirement | Source |
|---|---|---|
| FR-1 | Resume an interrupted import from the last committed batch. | PRODUCT-4821 |
| FR-2 | Report rows that cannot be replayed after three attempts. | PRODUCT-4821 |

### Non-functional requirements

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-1 | Replay adds latency to the import worker. | p95 overhead below 120 ms per batch | Load test with 10,000 rows |

## 4. Proposed Design

Store a checkpoint after every committed batch. The worker reads the checkpoint before retrying and skips rows already committed. The design assumes the database transaction and checkpoint write stay atomic.

## 5. Decision Ledger

| ID | Option | Trade-off | Decision |
|---|---|---|---|
| ALT-1 | Reprocess the whole file | Simpler recovery, but duplicate detection becomes ambiguous; rejected because large files can repeat customer-visible side effects. | Rejected |
| ALT-2 | Checkpoint every committed batch | More state to manage, but replay is bounded and idempotent. | Accepted |

## 6. Cross-Cutting Concerns

- Security: imported rows keep the same tenant authorization checks as the synchronous path.
- Observability: emit `import.replay.started` and `import.replay.failed` metrics with tenant and import IDs.
- Cost: checkpoint storage is small compared with order payload storage.

## 7. Rollout, Migration, and Rollback

### Rollout

Enable for five internal tenants, then for 20% of customers after one week without replay incidents.

### Migration

Existing interrupted imports remain manual. New checkpoints start with imports created after deployment.

### Rollback

Rollback trigger: replay failure rate above 2% for 15 minutes or any duplicate confirmed order. Disable the `order-import-replay` flag, which restores the current manual recovery path while preserving already-written checkpoints.

## 8. Testing and Acceptance

| Requirement | Test or acceptance check |
|---|---|
| FR-1 | Integration test kills the worker after batch two and proves batch three is not duplicated. |
| FR-2 | Fixture with malformed rows proves the dead-letter report after three attempts. |
| NFR-1 | Load test with 10,000 rows stays below the 120 ms p95 overhead target. |

## 9. Risks and Open Questions

### Risks

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Checkpoint and order commit drift apart | Duplicate or skipped rows | Keep both writes in one transaction and test crash points. | Maya |

### Open Questions

| ID | Question | Owner | Due |
|---|---|---|---|
| OQ-1 | Should support teams be able to force-replay a dead-lettered row? | Priya | 2026-02-01 |

## 10. Change Log

| Version | Date | Change | Author |
|---|---|---|---|
| 1.0 | 2026-01-20 | Approved after design review. | Maya |
"""


def rules(result):
    return {finding.rule for finding in result.findings}


def test_valid_spec_passes():
    result = validate_markdown(MINIMAL_VALID_SPEC, source="valid.md")
    assert result.ok, result.findings


def test_missing_decision_ledger_fails():
    spec = MINIMAL_VALID_SPEC.replace("## 5. Decision Ledger", "## 5. Options")
    result = validate_markdown(spec, source="missing.md")
    assert not result.ok
    assert "missing-section" in rules(result)


def test_placeholder_text_fails():
    spec = MINIMAL_VALID_SPEC.replace("Maya Chen", "TBD", 1)
    result = validate_markdown(spec, source="placeholder.md")
    assert not result.ok
    assert "placeholder-text" in rules(result)


def test_duplicate_requirement_id_fails():
    spec = MINIMAL_VALID_SPEC.replace("| FR-2 |", "| FR-1 |", 1)
    result = validate_markdown(spec, source="duplicate.md")
    assert not result.ok
    assert "duplicate-requirement-id" in rules(result)


def test_nfr_without_numeric_target_fails():
    spec = MINIMAL_VALID_SPEC.replace("p95 overhead below 120 ms per batch", "low overhead")
    result = validate_markdown(spec, source="nfr.md")
    assert not result.ok
    assert "unmeasurable-nfr" in rules(result)


def test_requirement_must_be_traced_to_acceptance():
    spec = MINIMAL_VALID_SPEC.replace("| FR-2 | Fixture with malformed rows proves the dead-letter report after three attempts. |\n", "")
    result = validate_markdown(spec, source="trace.md")
    assert not result.ok
    assert "untraced-requirement" in rules(result)


def test_open_question_needs_owner_and_due_date():
    spec = MINIMAL_VALID_SPEC.replace("| OQ-1 | Should support teams be able to force-replay a dead-lettered row? | Priya | 2026-02-01 |", "| OQ-1 | Should support teams be able to force-replay a dead-lettered row? |  |  |")
    result = validate_markdown(spec, source="open-question.md")
    assert not result.ok
    assert "malformed-open-question" in rules(result)


def test_approved_spec_needs_change_log_entry():
    spec = MINIMAL_VALID_SPEC.replace("| 1.0 | 2026-01-20 | Approved after design review. | Maya |\n", "")
    result = validate_markdown(spec, source="changelog.md")
    assert not result.ok
    assert "missing-change-log-entry" in rules(result)


def test_alternative_needs_rejection_reason():
    spec = MINIMAL_VALID_SPEC.replace("rejected because large files can repeat customer-visible side effects", "not chosen")
    result = validate_markdown(spec, source="alternative.md")
    assert not result.ok
    assert "weak-alternative-rationale" in rules(result)


def test_rollback_needs_trigger_and_action():
    spec = MINIMAL_VALID_SPEC.replace("Rollback trigger: replay failure rate above 2% for 15 minutes or any duplicate confirmed order. Disable the `order-import-replay` flag, which restores the current manual recovery path while preserving already-written checkpoints.", "Roll back if necessary.")
    result = validate_markdown(spec, source="rollback.md")
    assert not result.ok
    assert "weak-rollback-plan" in rules(result)


def test_blank_cross_cutting_section_fails():
    spec = MINIMAL_VALID_SPEC.replace("- Security: imported rows keep the same tenant authorization checks as the synchronous path.\n- Observability: emit `import.replay.started` and `import.replay.failed` metrics with tenant and import IDs.\n- Cost: checkpoint storage is small compared with order payload storage.\n", "")
    result = validate_markdown(spec, source="blank-cross-cutting.md")
    assert not result.ok
    assert "thin-cross-cutting" in rules(result)

def test_companion_example_is_clean():
    text = Path("example-filled-spec.md").read_text(encoding="utf-8")
    result = validate_markdown(text, source="example-filled-spec.md")
    assert result.ok, result.findings


def test_broken_fixture_fails_with_expected_rules():
    text = Path("broken-spec.fixture.md").read_text(encoding="utf-8")
    result = validate_markdown(text, source="broken-spec.fixture.md")
    assert not result.ok
    assert {
        "placeholder-text",
        "unmeasurable-nfr",
        "untraced-requirement",
        "weak-rollback-plan",
        "malformed-open-question",
    }.issubset(rules(result))

SPANISH_VALID_SPEC = MINIMAL_VALID_SPEC.replace("# Technical Specification: Order Import Recovery", "# Especificación Técnica: Recuperación de Importación de Pedidos")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("| Status | approved |", "| Estado | aprobada |")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("| Owner | Maya Chen |", "| Responsable | Maya Chen |")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("| Approval date | 2026-01-20 |", "| Fecha de aprobación | 2026-01-20 |")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 1. Context and Scope", "## 1. Contexto y Alcance")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 2. Goals and Non-Goals", "## 2. Objetivos y No Objetivos")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 4. Proposed Design", "## 4. Diseño Propuesto")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 5. Decision Ledger", "## 5. Registro de Decisiones")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 6. Cross-Cutting Concerns", "## 6. Preocupaciones Transversales")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 7. Rollout, Migration, and Rollback", "## 7. Rollout, Migración y Rollback")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 8. Testing and Acceptance", "## 8. Pruebas y Aceptación")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 9. Risks and Open Questions", "## 9. Riesgos y Preguntas Abiertas")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("## 10. Change Log", "## 10. Registro de Cambios")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("### Risks", "### Riesgos")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("### Open Questions", "### Preguntas Abiertas")
SPANISH_VALID_SPEC = SPANISH_VALID_SPEC.replace("rejected because", "rechazada porque")


def test_spanish_spec_uses_localized_sections_and_metadata():
    result = validate_markdown(SPANISH_VALID_SPEC, source="valid.es.md")
    assert result.ok, result.findings

def test_companion_spanish_example_is_clean():
    text = Path("example-filled-spec.es.md").read_text(encoding="utf-8")
    result = validate_markdown(text, source="example-filled-spec.es.md")
    assert result.ok, result.findings

