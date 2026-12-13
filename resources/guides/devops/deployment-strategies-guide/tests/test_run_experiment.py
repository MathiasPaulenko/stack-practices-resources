import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import run_experiment as rx


class ExperimentParsingTest(unittest.TestCase):
    def test_parse_response_line(self):
        row = rx.parse_response_line("1797130000.123,500,v2,4.21\n")
        self.assertEqual(row["status"], 500)
        self.assertEqual(row["version"], "v2")
        self.assertIsNone(rx.parse_response_line("# comment"))
        self.assertIsNone(rx.parse_response_line("not-a-row"))

    def test_analyze_rows_computes_control_loop_metrics(self):
        rows = []
        for i in range(30):
            rows.append({"t": 99.0 + i / 30, "status": 200, "version": "v1", "latency_ms": 2})
        rows.extend([
            {"t": 100.2, "status": 200, "version": "v2", "latency_ms": 2},
            {"t": 100.4, "status": 500, "version": "v2", "latency_ms": 2},
            {"t": 100.7, "status": 500, "version": "v2", "latency_ms": 2},
            {"t": 101.0, "status": 200, "version": "v1", "latency_ms": 2},
            {"t": 101.4, "status": 500, "version": "v2", "latency_ms": 2},
            {"t": 102.0, "status": 200, "version": "v1", "latency_ms": 2},
        ])
        events = {"trigger_host": 100.0, "detection_host": 100.8, "rollback_host": 100.9}
        result = rx.analyze_rows(rows, events, 0.0, "rolling", 1)
        self.assertEqual(result["v2_requests"], 4)
        self.assertEqual(result["v2_error_requests"], 3)
        self.assertAlmostEqual(result["trigger_to_first_v2_s"], 0.2)
        self.assertAlmostEqual(result["trigger_to_detection_s"], 0.8)
        self.assertAlmostEqual(result["trigger_to_rollback_start_s"], 0.9)
        self.assertAlmostEqual(result["first_error_to_detection_s"], 0.4)
        self.assertAlmostEqual(result["rollback_start_to_last_v2_s"], 0.5)
        self.assertAlmostEqual(result["trigger_to_last_v2_s"], 1.4)

    def test_max_v2_share_uses_only_populated_buckets(self):
        rows = [{"t": 100.0 + i / 20, "status": 200, "version": "v2" if i < 10 else "v1", "latency_ms": 1} for i in range(20)]
        self.assertEqual(rx.max_v2_share(rows, 100.0), 0.5)

    def test_scripted_window_verdict_matches_canary_threshold(self):
        rows = [
            {"t": 99.0, "status": 200, "version": "v1", "latency_ms": 1},
            {"t": 99.1, "status": 200, "version": "v2", "latency_ms": 1},
            {"t": 99.2, "status": 500, "version": "v2", "latency_ms": 1},
        ]
        healthy, sample_size = rx.scripted_window_verdict(rows, 100.0)
        self.assertFalse(healthy)
        self.assertEqual(sample_size, 2)
        healthy, sample_size = rx.scripted_window_verdict(rows[:1], 100.0)
        self.assertTrue(healthy)
        self.assertEqual(sample_size, 0)


if __name__ == "__main__":
    unittest.main()
