"""Regression checks for generated database-views evidence assets."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SCRIPT = ROOT / "scripts" / "build-evidence.py"


class BuildEvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, check=True)

    def test_new_evidence_svgs_are_generated_in_all_variants(self):
        for stem in ["dbviews-read-cost", "dbviews-mysql-swap-timeline", "dbviews-storage-compression"]:
            for suffix in [".svg", "-mobile.svg", ".es.svg", "-mobile.es.svg"]:
                self.assertTrue((RESULTS / f"{stem}{suffix}").is_file(), f"missing {stem}{suffix}")

    def test_read_cost_chart_uses_measured_absolute_latencies(self):
        svg = (RESULTS / "dbviews-read-cost.svg").read_text(encoding="utf-8")
        for expected in ["841.68ms", "1.23ms", "144.61ms", "1.66ms", "1506.06ms", "1.35ms"]:
            self.assertIn(expected, svg)

    def test_mysql_swap_chart_uses_reader_sample_evidence(self):
        svg = (RESULTS / "dbviews-mysql-swap-timeline.svg").read_text(encoding="utf-8")
        self.assertIn("51.22ms", svg)
        self.assertIn("137 samples", svg)
        self.assertIn("0 errors", svg)

    def test_write_cost_chart_includes_absolute_batch_times(self):
        svg = (RESULTS / "dbviews-write-cost.svg").read_text(encoding="utf-8")
        for expected in ["62.99ms", "64.99ms", "64.64ms", "93.29ms", "27.30ms", "58.59ms"]:
            self.assertIn(expected, svg)

    def test_spanish_read_cost_chart_is_localized(self):
        svg = (RESULTS / "dbviews-read-cost.es.svg").read_text(encoding="utf-8")
        self.assertIn("¿Cuánto cuesta leer el reporte una vez?", svg)
        self.assertIn("841,68ms", svg)

    def test_spanish_chart_preserves_semantic_version_numbers(self):
        svg = (RESULTS / "dbviews-mysql-swap-timeline.es.svg").read_text(encoding="utf-8")
        self.assertIn("MySQL 8.4.13", svg)

    def test_read_cost_desktop_legend_stays_clear_of_footer(self):
        svg = (RESULTS / "dbviews-read-cost.svg").read_text(encoding="utf-8")
        legend_positions = [float(part.split('x="', 1)[1].split('"', 1)[0]) for part in svg.split('<rect ') if 'width="12" height="12"' in part]
        self.assertTrue(legend_positions)
        self.assertGreaterEqual(min(legend_positions), 700)

    def test_storage_chart_uses_clean_size_tick_labels(self):
        svg = (RESULTS / "dbviews-storage-compression.svg").read_text(encoding="utf-8")
        self.assertIn(">1MiB<", svg)
        self.assertIn(">16MiB<", svg)
        self.assertNotIn(">1.0MiB<", svg)


if __name__ == "__main__":
    unittest.main()
