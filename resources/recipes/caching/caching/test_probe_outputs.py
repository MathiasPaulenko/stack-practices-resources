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


if __name__ == "__main__":
    unittest.main()
