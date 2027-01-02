import csv
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "evidence" / "results.json"

EXPECTED_PROBE_IDS = {
    "python-kwargs-order",
    "python-typed-key",
    "python-unhashable-key",
    "python-none-result",
    "python-mutable-result",
    "python-memory-bound",
    "python-ttl-semantics",
    "python-concurrent-coalescing",
    "python-async-coroutine-reuse",
    "js-object-identity-key",
    "js-stable-key-serialization",
    "js-undefined-value",
    "js-mutable-result",
    "js-memory-bound",
    "js-ttl-semantics",
    "js-async-coalescing",
    "js-rejection-poisoning",
    "java-key-equality",
    "java-null-loader-result",
    "java-mutable-key",
    "java-mutable-result",
    "java-memory-bound",
    "java-ttl-semantics",
    "java-concurrent-coalescing",
    "java-recursive-computeifabsent",
}


class ProbeOutputsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RESULTS.exists():
            raise AssertionError("results.json has not been generated yet")
        cls.data = json.loads(RESULTS.read_text(encoding="utf-8"))
        cls.probes = {probe["id"]: probe for probe in cls.data["probes"]}

    def test_all_expected_probes_are_present(self):
        self.assertEqual(EXPECTED_PROBE_IDS, set(self.probes))

    def test_every_probe_passes_its_oracle(self):
        failures = [probe_id for probe_id, probe in self.probes.items() if not probe["pass"]]
        self.assertEqual([], failures)

    def test_methodology_pins_runtime_and_library_versions(self):
        methodology = self.data["methodology"]
        self.assertRegex(methodology["measuredAt"], r"^\d{4}-\d{2}-\d{2}$")
        for runtime in ("python", "node", "java"):
            self.assertIn(runtime, methodology)
            self.assertTrue(methodology[runtime]["runtime"])
        self.assertTrue(methodology["python"]["cachetools"])
        self.assertTrue(methodology["node"]["lruCache"])
        self.assertTrue(methodology["java"]["caffeine"])

    def test_csv_and_transcripts_are_materialized(self):
        csv_path = ROOT / "evidence" / "results.csv"
        self.assertTrue(csv_path.exists())
        with csv_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(EXPECTED_PROBE_IDS), len(rows))
        for name in ("python-output.txt", "node-output.txt", "java-output.txt"):
            path = ROOT / "evidence" / name
            self.assertTrue(path.exists(), name)
            self.assertGreater(path.stat().st_size, 100, name)

    def test_inline_examples_exist(self):
        for relative in (
            "examples/python_memoize_bounded.py",
            "examples/js_memoize_bounded.mjs",
            "examples/BoundedMemoization.java",
        ):
            self.assertTrue((ROOT / relative).exists(), relative)

    def test_inline_examples_were_executed(self):
        for name in ("python-example-output.txt", "node-example-output.txt", "java-example-output.txt"):
            path = ROOT / "evidence" / name
            self.assertTrue(path.exists(), name)
            self.assertIn("memoized", path.read_text(encoding="utf-8").lower())
        java_output = (ROOT / "evidence" / "java-example-output.txt").read_text(encoding="utf-8")
        self.assertIn("artifactConcurrentLoaderCalls=1", java_output)
        self.assertIn("sameImmutableInstance=true", java_output)
        self.assertNotIn("[compile stderr]", java_output)
        self.assertNotIn("Annotation processing", java_output)

    def test_copyable_artifact_semantics_are_exercised(self):
        python_memory = self.probes["python-memory-bound"]["details"]
        self.assertTrue(python_memory["artifactEvictsBeyondMax"])
        self.assertEqual(6, python_memory["artifactLoaderCalls"])

        self.assertEqual(1, self.probes["python-none-result"]["details"]["loaderCalls"])

        python_concurrency = self.probes["python-concurrent-coalescing"]["details"]
        self.assertEqual(5, python_concurrency["lruCacheLoaderCalls"])
        self.assertEqual(1, python_concurrency["coalescedLoaderCalls"])

        js_memory = self.probes["js-memory-bound"]["details"]
        self.assertTrue(js_memory["artifactEvictsBeyondMax"])
        self.assertEqual(6, js_memory["artifactLoaderCalls"])

        self.assertTrue(self.probes["js-undefined-value"]["details"]["artifactMemoizesUndefined"])
        self.assertEqual(1, self.probes["js-async-coalescing"]["details"]["promiseCacheLoaderCalls"])
        self.assertEqual(2, self.probes["js-rejection-poisoning"]["details"]["correctLoaderCalls"])

        java_null = self.probes["java-null-loader-result"]["details"]
        self.assertEqual(2, java_null["nullLoaderCalls"])
        self.assertEqual(0, java_null["estimatedSize"])


class CopyCostEvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = ROOT / "evidence" / "copy-cost.json"
        if not cls.path.exists():
            raise AssertionError("copy-cost.json has not been generated yet")
        cls.data = json.loads(cls.path.read_text(encoding="utf-8"))
        cls.measurements = cls.data["measurements"]

    def test_copy_cost_matrix_is_complete(self):
        combinations = {(row["runtime"], row["sizeClass"]) for row in self.measurements}
        expected = {
            (runtime, size)
            for runtime in ("python", "node", "java")
            for size in ("small", "medium", "large")
        }
        self.assertEqual(expected, combinations)
        self.assertEqual(9, len(self.measurements))

    def test_copy_cost_methodology_is_traceable(self):
        methodology = self.data["methodology"]
        self.assertRegex(methodology["measuredAt"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("median", methodology["timer"].lower())
        self.assertIn("monotonic", methodology["timer"].lower())
        for runtime in ("python", "node", "java"):
            environment = methodology[runtime]
            self.assertTrue(environment["runtime"])
            self.assertTrue(environment["machine"])
            self.assertGreater(environment["cpuCount"], 0)

    def test_copy_cost_measurements_show_scaling_and_copy_overhead(self):
        for row in self.measurements:
            reference = row["reference"]["medianNsPerHit"]
            copy = row["copy"]["medianNsPerHit"]
            self.assertGreater(reference, 0, row)
            self.assertGreater(copy, reference, row)
            self.assertNotIn("copyOverheadRatio", row)
        for runtime in ("python", "node", "java"):
            rows = {row["sizeClass"]: row for row in self.measurements if row["runtime"] == runtime}
            self.assertGreater(
                rows["large"]["copy"]["medianNsPerHit"],
                rows["small"]["copy"]["medianNsPerHit"],
                runtime,
            )
            self.assertLess(rows["small"]["encodedBytes"], rows["medium"]["encodedBytes"])
            self.assertLess(rows["medium"]["encodedBytes"], rows["large"]["encodedBytes"])

    def test_copy_cost_csv_is_materialized(self):
        csv_path = ROOT / "evidence" / "copy-cost.csv"
        self.assertTrue(csv_path.exists())
        with csv_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(9, len(rows))
        self.assertNotIn("copyOverheadRatio", rows[0])
        self.assertEqual(
            {(row["runtime"], row["sizeClass"]) for row in self.measurements},
            {(row["runtime"], row["sizeClass"]) for row in rows},
        )

    def test_copy_cost_svgs_are_generated_from_the_dataset(self):
        for lang in ("en", "es"):
            for variant, width in (("", 920), ("-mobile", 390)):
                name = f"memoization-copy-cost{variant}.{lang}.svg"
                path = ROOT / "evidence" / name
                self.assertTrue(path.exists(), name)
                text = path.read_text(encoding="utf-8")
                self.assertIn(f'width="{width}"', text)
                self.assertIn(self.data["methodology"]["measuredAt"], text)
                self.assertNotIn("PLACEHOLDER", text)
                self.assertIn('stroke-opacity="0.45"', text)
                row = next(
                    item for item in self.measurements
                    if item["runtime"] == "python" and item["sizeClass"] == "large"
                )
                self.assertIn(str(round(row["copy"]["medianNsPerHit"])), text)


if __name__ == "__main__":
    unittest.main()
