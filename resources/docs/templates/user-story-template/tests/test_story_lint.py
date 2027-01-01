import unittest
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from story_lint import evaluate_story, extract_story_parts

ROOT = Path(__file__).resolve().parents[1]


class ExtractStoryPartsTest(unittest.TestCase):
    def test_extracts_multiline_english_story(self):
        text = """**User Need**

**As a** Terraform maintainer
**I want** to store state outside the hosted service
**so that** the team can reduce platform dependency
"""
        parts = extract_story_parts(text)
        self.assertIsNotNone(parts)
        self.assertEqual(parts.role, "Terraform maintainer")
        self.assertIn("store state", parts.goal)
        self.assertIn("reduce platform dependency", parts.benefit)

    def test_extracts_spanish_story(self):
        text = """Como cliente de la aplicación móvil,
quiero saber inmediatamente cuando cambia el estado de mi pedido,
para poder seguir la entrega sin abrir la aplicación repetidamente.
"""
        parts = extract_story_parts(text)
        self.assertIsNotNone(parts)
        self.assertEqual(parts.role, "cliente de la aplicación móvil")
        self.assertIn("saber inmediatamente", parts.goal)
        self.assertIn("seguir la entrega", parts.benefit)

    def test_prefers_real_story_over_incidental_as_a_in_title(self):
        text = """Design for new jump bar links within Learning Area as a table of contents in the sidebar
# User story
As a user, I want to jump between page sections, so that I do not have to scroll long distances.
"""
        parts = extract_story_parts(text)
        self.assertIsNotNone(parts)
        self.assertEqual(parts.role, "user")
        self.assertNotIn("table of contents", parts.role)


class EvaluateStoryTest(unittest.TestCase):
    def test_filled_english_example_passes(self):
        result = evaluate_story((ROOT / "filled-example-push-notifications.md").read_text(encoding="utf-8"))
        self.assertTrue(result.passed)
        self.assertEqual(result.score, 10)

    def test_filled_spanish_example_passes(self):
        result = evaluate_story((ROOT / "examples/filled-example-order-alerts.es.md").read_text(encoding="utf-8"))
        self.assertTrue(result.passed)
        self.assertEqual(result.score, 10)

    def test_mini_spec_fails(self):
        result = evaluate_story((ROOT / "examples/bad-story-mini-spec.md").read_text(encoding="utf-8"))
        self.assertFalse(result.passed)
        self.assertFalse(result.checks["role_is_specific"])
        self.assertFalse(result.checks["implementation_details_stay_out"])
        self.assertFalse(result.checks["scope_boundary_present"])

    def test_blank_templates_fail_on_blocking_placeholders(self):
        for name in ["user-story-template.md", "user-story-template.es.md"]:
            with self.subTest(name=name):
                result = evaluate_story((ROOT / name).read_text(encoding="utf-8"))
                self.assertFalse(result.passed)
                self.assertIn("placeholders_replaced", result.blocking_failures)

    def test_each_documented_check_has_negative_coverage(self):
        base = (ROOT / "filled-example-push-notifications.md").read_text(encoding="utf-8")
        without_negative_paths = "\n".join(
            line for line in base.splitlines() if "same status change is received twice" not in line
        )
        constraints_start = base.index("## Constraints and Non-Functional Notes")
        constraints_end = base.index("## Out of Scope")
        without_nonfunctional = (
            base[:constraints_start]
            + "## Constraints and Non-Functional Notes\n\n- The team agreed on the rollout timing.\n\n"
            + base[constraints_end:]
        )
        scope_start = base.index("## Out of Scope")
        scope_end = base.index("## Open Questions")
        without_scope = base[:scope_start] + base[scope_end:]
        acceptance_start = base.index("## Acceptance Criteria")
        acceptance_end = base.index("## Constraints and Non-Functional Notes")
        vague_criteria = (
            base[:acceptance_start]
            + "## Acceptance Criteria\n\n- It behaves correctly.\n- Users are happy.\n\n"
            + base[acceptance_end:]
        )
        without_confirmation = base.replace("## Acceptance Criteria", "## Review Notes").replace(
            "Every acceptance criterion can be verified", "Every check can be verified"
        )
        mutations = {
            "goal_is_outcome": base.replace(
                "know immediately when my order status changes", "use Firebase Cloud Messaging"
            ),
            "benefit_is_explicit": base.replace(
                "I can track delivery without repeatedly opening the app.", "x."
            ),
            "confirmation_present": without_confirmation,
            "criterion_is_testable": vague_criteria,
            "negative_or_edge_path_present": without_negative_paths,
            "nonfunctional_constraint_addressed": without_nonfunctional,
            "scope_boundary_present": without_scope,
            "placeholders_replaced": base + "\nTODO clarify the owner.\n",
            "implementation_details_stay_out": base.replace(
                "know immediately when my order status changes", "call the notification API"
            ),
        }
        for check, text in mutations.items():
            with self.subTest(check=check):
                result = evaluate_story(text)
                self.assertFalse(result.checks[check])

if __name__ == "__main__":
    unittest.main()
