import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import build_charts as bc


class TrafficChartParsingTest(unittest.TestCase):
    def test_parse_response_row(self):
        row = bc.parse_response_row("1797130000.123,500,v2,4.21\n")
        self.assertEqual(row["status"], 500)
        self.assertEqual(row["version"], "v2")
        self.assertIsNone(bc.parse_response_row("# comment"))
        self.assertIsNone(bc.parse_response_row("not-a-row"))

    def test_traffic_buckets_split_stable_ok_and_error_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw_dir = Path(tmp)
            log = raw_dir / "deployment-strategies-measurements-rolling-run-1.log"
            log.write_text(
                "100.05,200,v1,2\n"
                "100.20,200,v2,2\n"
                "100.40,500,v2,2\n"
                "101.10,200,v2,2\n",
                encoding="utf-8",
            )
            run_row = {
                "arm": "rolling",
                "run": 1,
                "trigger_time": 100.0,
            }
            buckets = bc.traffic_buckets(run_row, raw_dir, seconds=3)
        self.assertEqual(buckets[0]["stable"], 1)
        self.assertEqual(buckets[0]["v2_ok"], 1)
        self.assertEqual(buckets[0]["v2_err"], 1)
        self.assertEqual(buckets[1]["v2_ok"], 1)
        self.assertEqual(buckets[2]["total"], 0)

    def test_capacity_series_integrates_step_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw_dir = Path(tmp)
            log = raw_dir / "deployment-strategies-measurements-rolling-run-1-pods.json"
            log.write_text(json.dumps([
                {"t": 99.0, "total": 4, "ready": 4},
                {"t": 100.5, "total": 5, "ready": 5},
                {"t": 102.0, "total": 4, "ready": 4},
            ]), encoding="utf-8")
            run_row = {"arm": "rolling", "run": 1, "trigger_time": 100.0}
            samples = bc.capacity_samples(run_row, raw_dir)
            series = bc.capacity_series(samples, seconds=3)
            stats = bc.capacity_stats(series, seconds=3)
        self.assertEqual(series, [(0.0, 1.0), (0.5, 1.25), (2.0, 1.0), (3.0, 1.0)])
        self.assertAlmostEqual(stats["peak"], 1.25)
        self.assertAlmostEqual(stats["mean"], 1.125)

    def test_representative_runs_choose_rows_closest_to_zero_v2_median(self):
        payload = {"runs": []}
        for arm in bc.ARMS:
            for run, zero in [(1, 4.0), (2, 5.0), (3, 6.0)]:
                payload["runs"].append({
                    "arm": arm,
                    "run": run,
                    "trigger_to_last_v2_s": zero,
                })
        selected = bc.representative_runs(payload)
        self.assertEqual({arm: row["run"] for arm, row in selected.items()}, {
            "rolling": 2,
            "bluegreen": 2,
            "canary": 2,
        })


if __name__ == "__main__":
    unittest.main()
