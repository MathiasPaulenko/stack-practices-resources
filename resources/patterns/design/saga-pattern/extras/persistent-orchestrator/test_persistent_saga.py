import tempfile
import unittest
from pathlib import Path

from persistent_saga import PersistentSagaOrchestrator, SagaStateStore, Step


class PersistentSagaTest(unittest.TestCase):
    def make_store(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return SagaStateStore(Path(directory.name) / "sagas.db")

    def test_successful_saga_persists_completed_state(self):
        store = self.make_store()
        self.addCleanup(store.close)
        calls = []
        steps = [
            Step("reserve_inventory", lambda ctx: calls.append("reserve"), lambda ctx: calls.append("release")),
            Step("charge_payment", lambda ctx: calls.append("charge"), lambda ctx: calls.append("refund")),
        ]
        orchestrator = PersistentSagaOrchestrator(store, steps)

        saga_id = orchestrator.execute("order-1", {})

        self.assertEqual(calls, ["reserve", "charge"])
        self.assertEqual(store.state(saga_id)["status"], "COMPLETED")
        self.assertEqual(store.completed_steps(saga_id), ["reserve_inventory", "charge_payment"])

    def test_failure_compensates_completed_steps_in_reverse_order(self):
        store = self.make_store()
        self.addCleanup(store.close)
        calls = []

        def fail(ctx):
            raise RuntimeError("Payment declined")

        steps = [
            Step("reserve_inventory", lambda ctx: calls.append("reserve"), lambda ctx: calls.append("release")),
            Step("charge_payment", fail, lambda ctx: calls.append("refund")),
        ]
        orchestrator = PersistentSagaOrchestrator(store, steps)

        saga_id = orchestrator.execute("order-2", {})

        self.assertEqual(calls, ["reserve", "release"])
        self.assertEqual(store.state(saga_id)["status"], "COMPENSATED")
        self.assertEqual(store.completed_steps(saga_id), [])

    def test_stuck_sagas_returns_old_running_or_compensating_rows(self):
        store = self.make_store()
        self.addCleanup(store.close)
        saga_id = store.create_saga("order-stuck", "order-fulfillment")
        store.update_state(saga_id, "COMPENSATING", "charge_payment", "Payment declined")
        store.connection.execute(
            "UPDATE saga_state SET updated_at = ? WHERE saga_id = ?",
            ("2000-01-01T00:00:00+00:00", saga_id),
        )
        store.connection.commit()

        stuck = store.stuck_sagas(older_than_minutes=5)

        self.assertEqual([row["saga_id"] for row in stuck], [saga_id])

    def test_resume_finishes_compensation_after_a_crash(self):
        store = self.make_store()
        self.addCleanup(store.close)
        calls = []
        steps = [
            Step("reserve_inventory", lambda ctx: None, lambda ctx: calls.append("release")),
            Step("charge_payment", lambda ctx: None, lambda ctx: calls.append("refund")),
        ]
        saga_id = store.create_saga("order-3", "order-fulfillment")
        store.upsert_step(saga_id, "reserve_inventory", "COMPLETED")
        store.upsert_step(saga_id, "charge_payment", "COMPLETED")
        store.update_state(saga_id, "COMPENSATING", "schedule_shipping", "Shipping unavailable")

        orchestrator = PersistentSagaOrchestrator(store, steps)
        orchestrator.resume(saga_id, {})

        self.assertEqual(calls, ["refund", "release"])
        self.assertEqual(store.state(saga_id)["status"], "COMPENSATED")


if __name__ == "__main__":
    unittest.main()
